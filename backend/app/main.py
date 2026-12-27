import base64
import json
import re
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import text
from fastapi import Request
from .database import engine, Base
from .engine import review_files, added_lines
from .ai import configured, provider, model
from .github import github, pages
from .auth import router as auth_router, enabled, authorized, protect, setting
from .automation import router as automation_router
from .quality import supported
from .integrations import connected_repo, router as integrations_router

if engine.dialect.name == "sqlite":
    Base.metadata.create_all(engine)
app = FastAPI(title="CodeSentinel AI", version="0.3.0")
app.middleware("http")(protect)
app.include_router(auth_router)
app.include_router(integrations_router)
app.include_router(automation_router)


class ReviewInput(BaseModel):
    title: str = Field(default="Code review", max_length=160)
    code: str = Field(default="", max_length=100_000)
    repository: str = Field(default="local/playground", max_length=200)
    pull_number: int | None = Field(default=None, ge=1)
    filename: str = Field(
        default="snippet.py", pattern=r"^snippet\.(py|js|jsx|ts|tsx|java)$"
    )
    repository_review: bool = False
    use_ai: bool = False
    consent: bool = False


@app.get("/api/health")
def health(request: Request):
    return dict(
        status="ok",
        github_configured=bool(setting("GITHUB_TOKEN") or setting("GITHUB_APP_ID")),
        ai_configured=configured(),
        provider=provider(),
        login_required=not authorized(request),
        oauth=enabled(),
        model=model(),
        app_mode=bool(setting("GITHUB_APP_ID")),
        webhooks=bool(setting("WEBHOOK_SECRET")),
        polling=setting("POLL_OPEN_PRS") == "true",
        auto_publish=setting("AUTO_PUBLISH") == "true",
        auto_ai=bool(setting("AUTO_AI_REPO_IDS")),
        database=engine.dialect.name,
    )


@app.get("/api/repositories")
async def repositories():
    if setting("GITHUB_APP_ID"):
        items = pages("/installation/repositories", "repositories")
    elif setting("GITHUB_TOKEN"):
        items = pages("/user/repos")
    else:
        return []
    return [
        dict(
            name=r["full_name"],
            private=r["private"],
            language=r["language"],
            url=r["html_url"],
        )
        async for r in items
    ]


@app.get("/api/repositories/{owner}/{repo}/pulls")
async def pulls(owner: str, repo: str):
    return [
        dict(number=p["number"], title=p["title"])
        async for p in pages(f"/repos/{owner}/{repo}/pulls")
    ]


@app.get("/api/reviews")
def reviews(limit: int = 50, offset: int = 0):
    if not 1 <= limit <= 200 or offset < 0:
        raise HTTPException(400, "Invalid review page.")
    stamp = (
        "payload::json ->> 'created_at'"
        if engine.dialect.name == "postgresql"
        else "json_extract(payload,'$.created_at')"
    )
    with engine.connect() as conn:
        rows = conn.execute(
            text(
                "SELECT payload FROM reviews ORDER BY "
                + stamp
                + " DESC,id DESC LIMIT :n OFFSET :start"
            ),
            {"n": limit, "start": offset},
        )
        return [json.loads(row[0]) for row in rows]


@app.get("/api/reviews/{review_id}")
def review(review_id: str):
    with engine.connect() as conn:
        row = conn.execute(
            text("SELECT payload FROM reviews WHERE id=:id"), {"id": review_id}
        ).first()
    if not row:
        raise HTTPException(404, "Review not found")
    return json.loads(row[0])


@app.get("/api/reviews/{review_id}/issues")
def issues_for_review(review_id: str):
    return review(review_id)["issues"]


@app.get("/api/analytics")
def analytics():
    from collections import Counter

    with engine.connect() as conn:
        rows = [
            json.loads(r[0]) for r in conn.execute(text("SELECT payload FROM reviews"))
        ]
    rated = [i["accepted"] for row in rows for i in row["issues"] if "accepted" in i]
    return dict(
        feedback_count=len(rated),
        acceptance_rate=sum(rated) / len(rated) if rated else None,
        total_tokens=sum(r.get("usage", {}).get("total_tokens", 0) for r in rows),
        reviews=len(rows),
        severity=Counter(i["severity"] for row in rows for i in row["issues"]),
    )


@app.post("/api/reviews")
async def create_review(body: ReviewInput):
    started = time.monotonic()
    if body.use_ai and not body.consent:
        raise HTTPException(
            400, "Explicit consent is required to send source code to the AI provider."
        )
    if body.use_ai and not configured():
        raise HTTPException(
            400, "Configure the AI provider on the server to enable AI reviews."
        )
    changes = {}
    files, skipped = [], []
    sha = None
    if body.pull_number or body.repository_review:
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", body.repository):
            raise HTTPException(400, "Use an owner/repository name.")
    if body.repository_review:
        if body.pull_number or body.code:
            raise HTTPException(400, "Select one review target.")
        from urllib.parse import quote

        repo = await connected_repo(body.repository)
        base = "/repos/" + body.repository
        branch = repo["default_branch"]
        commit = await github(base + "/commits/" + quote(branch, safe=""))
        sha = commit["sha"]
        tree = await github(
            base + "/git/trees/" + commit["commit"]["tree"]["sha"],
            params={"recursive": "1"},
        )
        if tree["truncated"]:
            raise HTTPException(
                413, "Repository listing truncated. Review a pull request instead."
            )
        items = [
            i
            for i in tree["tree"]
            if i["type"] == "blob"
            and i["mode"] in ("100644", "100755")
            and supported(i["path"])
        ]
        if len(items) > 100 or sum(i["size"] for i in items) > 500000:
            raise HTTPException(
                413,
                "Default branch reviews support 100 supported files and 500 KB total. Review a PR instead.",
            )
        for item in items:
            if item["size"] > 100000:
                skipped.append(item["path"])
                continue
            blob = await github(base + "/git/blobs/" + item["sha"])
            try:
                files.append((item["path"], base64.b64decode(blob["content"]).decode()))
            except (UnicodeError, ValueError):
                skipped.append(item["path"])
        body.title = f"{body.repository} · {branch} at {sha[:8]}"
    elif body.pull_number:
        pr = await github(f"/repos/{body.repository}/pulls/{body.pull_number}")
        sha = pr["head"]["sha"]
        changed = []
        for page in range(1, 31):
            batch = await github(
                f"/repos/{body.repository}/pulls/{body.pull_number}/files",
                params={"per_page": 100, "page": page},
            )
            changed.extend(batch)
            if len(batch) < 100:
                break
        candidates = [
            f for f in changed if supported(f["filename"]) and f["status"] != "removed"
        ]
        if len(candidates) > 20:
            raise HTTPException(
                413, "Reviews support up to 20 supported files per review."
            )
        total = 0
        for item in candidates:
            from urllib.parse import quote

            content = await github(
                f"/repos/{body.repository}/contents/{quote(item['filename'], safe='/')}",
                params={"ref": pr["head"]["sha"]},
            )
            if content.get("size", 0) > 100_000 or content.get("encoding") != "base64":
                skipped.append(item["filename"])
                continue
            try:
                source = base64.b64decode(content["content"]).decode("utf-8")
            except (ValueError, UnicodeError):
                skipped.append(item["filename"])
                continue
            total += content["size"]
            if total > 500_000:
                raise HTTPException(413, "Review exceeds the 500 KB source limit.")
            changes[item["filename"]] = added_lines(item)
            files.append((item["filename"], source))
        if (
            len(changed) != pr["changed_files"]
            or (await github(f"/repos/{body.repository}/pulls/{body.pull_number}"))[
                "head"
            ]["sha"]
            != pr["head"]["sha"]
        ):
            raise HTTPException(409, "PR changed or file list incomplete. Retry.")
        body.title = pr["title"]
    elif body.code.strip():
        files = [(body.filename, body.code)]
    else:
        raise HTTPException(
            400, "Paste code or provide a repository and pull request number."
        )
    if not files:
        raise HTTPException(400, "No supported source files were available to analyze.")
    analysis = await review_files(
        files,
        changes=changes,
        skipped=skipped,
        use_ai=body.use_ai,
        origin=(body.repository, sha) if body.pull_number else None,
    )
    record = {
        "id": str(uuid4()),
        "title": body.title,
        "repository": body.repository,
        "number": body.pull_number,
        "created_at": datetime.now(timezone.utc).isoformat(),
        **analysis,
        "latency_ms": round((time.monotonic() - started) * 1000),
        "sha": sha,
        "demo": False,
    }
    with engine.begin() as conn:
        conn.execute(
            text("INSERT INTO reviews (id,payload) VALUES (:id,:payload)"),
            {"id": record["id"], "payload": json.dumps(record)},
        )
    return record


@app.exception_handler(httpx.RequestError)
async def network_error(request, exc):
    from fastapi.responses import JSONResponse

    return JSONResponse(
        status_code=502,
        content={
            "detail": "Could not reach the upstream provider. Check connectivity and retry."
        },
    )


dist = Path(__file__).resolve().parents[2] / "dist"
if dist.exists():
    app.mount("/", StaticFiles(directory=dist, html=True), name="frontend")
