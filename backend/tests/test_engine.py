import asyncio
import base64
import json
import time
from uuid import uuid4

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.app import ai, automation, engine, main
from backend.app.database import Job, Review, Repository, Publication, session

client = TestClient(main.app)


@pytest.mark.parametrize(
    "file", ["example.js", "example.jsx", "example.ts", "example.tsx", "Example.java"]
)
def test_other_languages(file):
    findings, tools = engine.static_file("class {", file)
    assert tools == ["Tree-sitter"]
    assert findings[0]["rule"] == "syntax"


def test_diff_and_dedup():
    patch = {
        "patch": "@@ -1,2 +1,3 @@\n import math\n+def add(x=[]): pass\n # note\n@@ -9 +10 @@\n-old\n+new",
        "additions": 2,
    }
    assert engine.added_lines(patch) == {2, 10}
    assert engine.added_lines(dict(patch, additions=4)) is None
    result = asyncio.run(
        engine.review_files(
            [("main.py", "import math\ndef add(x=[]): pass\n")],
            changes={"main.py": {2}},
        )
    )
    assert result["status"] == "Action needed"
    assert len(result["issues"]) == 1 and result["issues"][0]["inline"]
    assert {"Ruff", "Bandit"} <= set(result["engines"])


def test_ai_failure_keeps_static(monkeypatch):
    async def unavailable(*args):
        raise HTTPException(502, "Provider unavailable")

    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(ai, "suggest", unavailable)
    result = client.post(
        "/api/reviews", json={"code": "import math", "use_ai": True, "consent": True}
    ).json()
    assert result["status"] == "Partial" and result["issues"][0]["rule"] == "F401"
    assert client.get("/api/reviews/" + result["id"]).json()["incomplete"] == [
        "AI · Provider unavailable"
    ]


def test_local_provider(monkeypatch):
    monkeypatch.setenv("AI_PROVIDER", "ollama")

    async def fake(self, url, **kwargs):
        assert url == "http://127.0.0.1:11434/api/chat" and "headers" not in kwargs
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"message": {"content": '{"issues":[]}'}, "eval_count": 4},
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", fake)
    issues, usage = asyncio.run(ai.suggest([("main.py", "x=2")], []))
    assert not issues and usage["total_tokens"] == 4


def test_automatic_parity_retry_and_publication(monkeypatch):
    name = "acme/parity"
    sha = "f" * 40
    repo = dict(full_name=name, id=9876)
    with session() as db:
        db.add(Repository(name=name, github_id="9876", installation=""))
        db.commit()
    pr = dict(
        title="example",
        changed_files=1,
        state="open",
        head={"sha": sha},
        base={"repo": repo},
    )
    item = dict(
        filename="main.py",
        sha="a" * 40,
        status="modified",
        patch="@@ -0,0 +1 @@\n+import math",
        additions=1,
    )
    sent = []

    async def api(path, method="GET", **options):
        if method == "POST":
            sent.append(options["json"])
            raise HTTPException(502, "Lost response")
        if "blobs" in path or "contents" in path:
            return dict(
                content=base64.b64encode(b"import math").decode(),
                encoding="base64",
                size=11,
            )
        if path.endswith("/files"):
            return [item]
        return pr

    async def pages(path, *args, **kwargs):
        if path.endswith("/reviews"):
            yield dict(
                commit_id=sha,
                body=sent[0]["body"],
                html_url="https://github.com/acme/parity",
            )
        else:
            yield item

    calls = []

    async def suggest(*args):
        calls.append(args)
        return [], {"total_tokens": 2}

    monkeypatch.setattr(ai, "suggest", suggest)
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    monkeypatch.setattr(automation, "github", api)
    monkeypatch.setattr(main, "github", api)
    monkeypatch.setattr(automation, "pages", pages)
    monkeypatch.setattr(automation.run_job, "delay", lambda key: None)
    job_id = asyncio.run(automation.enqueue(repo, 9, sha, ""))["id"]
    with session() as db:
        job = db.get(Job, job_id)
        job.status = "failed"
        job.updated = int(time.time()) - 300
        db.commit()
    assert asyncio.run(automation.enqueue(repo, 9, sha, ""))["status"] == "queued"
    record = asyncio.run(automation.snapshot(job))
    manual = client.post(
        "/api/reviews", json=dict(repository=name, pull_number=9)
    ).json()
    assert (
        record["issues"] == manual["issues"] and record["issues"][0]["rule"] == "F401"
    )
    assert record["status"] == manual["status"] and not calls
    item["filename"] = "notes.md"
    assert asyncio.run(automation.snapshot(job))["status"] == "Skipped"
    item["filename"] = "main.py"
    monkeypatch.setenv("AUTO_AI_REPO_IDS", "9876")
    automation.run_job.run(job_id)
    assert len(calls) == 1
    with session() as db:
        stored = db.get(Job, job_id)
        review_id = stored.review_id
        assert stored.attempts == 2
        assert "AI" in json.loads(db.get(Review, review_id).payload)["engines"]
    url = "/api/reviews/" + review_id + "/publish"
    assert client.post(url, json={}).status_code == 502
    assert sent[0]["comments"][0]["line"] == 1
    assert client.post(url, json={}).is_success
    assert len(sent) == 1
    with session() as db:
        assert db.get(Publication, review_id).status == "published"


def test_pagination():
    for _ in range(2):
        client.post(
            "/api/reviews",
            json=dict(code="const n=1;", filename="snippet.ts", title=str(uuid4())),
        ).raise_for_status()
    first, second = client.get("/api/reviews?limit=2").json()
    assert first != second
    assert client.get("/api/reviews?limit=1&offset=1").json() == [second]
    assert client.get("/api/reviews?limit=500").status_code == 400
