import json, hashlib, hmac, base64
from fastapi.testclient import TestClient
from backend.app import automation as a
from backend.app.main import app
from backend.app.quality import complexity

client = TestClient(app)


def test_login_gate(monkeypatch):
    monkeypatch.setenv("GITHUB_OWNER_ID", "123")
    assert client.get("/api/reviews").status_code == 401
    assert client.get("/auth/github").status_code == 503
    for name in [
        "GITHUB_CLIENT_ID",
        "GITHUB_CLIENT_SECRET",
        "SESSION_SECRET",
        "PUBLIC_URL",
    ]:
        monkeypatch.setenv(name, "x" * 40)
    assert client.get("/auth/github", follow_redirects=False).status_code == 307
    assert client.get("/auth/callback?state=wrong&code=test").status_code == 400


def test_webhook_to_publication(monkeypatch):
    sha = "b" * 40
    posts = []

    async def github(path, method="GET", **kwargs):
        if method == "POST":
            posts.append(kwargs["json"])
            return {"html_url": "https://github.com/example/example"}
        if "blobs" in path:
            return dict(
                content=base64.b64encode(b"def func(x=[]): pass").decode(), size=20
            )
        if "pulls" in path:
            return dict(
                base=dict(repo=dict(id=12)),
                head=dict(sha=sha),
                state="open",
                changed_files=1,
                title="Change",
            )
        return dict(id=12, full_name="org/repo", permissions=dict(admin=True))

    async def pages(path):
        yield dict(filename="test.py", status="modified", sha="c" * 40)

    monkeypatch.setattr(a, "github", github)
    monkeypatch.setattr(a, "pages", pages)
    queued = []
    monkeypatch.setattr(a.run_job, "delay", queued.append)
    assert client.post(
        "/api/repositories/connect", json={"name": "org/repo"}
    ).is_success
    monkeypatch.setenv("WEBHOOK_SECRET", "test")
    monkeypatch.setenv("AUTO_PUBLISH", "true")
    body = json.dumps(
        dict(
            action="opened",
            number=7,
            repository=dict(id=12, full_name="org/repo"),
            pull_request=dict(head=dict(sha=sha)),
        )
    ).encode()
    headers = {"x-github-event": "pull_request"}

    def deliver():
        return client.post("/api/webhooks/github", headers=headers, content=body)

    assert deliver().status_code == 401
    headers["x-hub-signature-256"] = (
        "sha256=" + hmac.new(b"test", body, hashlib.sha256).hexdigest()
    )
    assert deliver().json()["status"] == "queued"
    assert deliver().json()["status"] == "duplicate"

    async def pulls(path):
        yield dict(number=7, state="open", head=dict(sha=sha))
        yield dict(number=8, state="open", head=dict(sha=sha), draft=True)

    from backend.app import integrations

    monkeypatch.setattr(integrations, "github", github)
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    monkeypatch.setattr(a, "pages", pulls)
    assert client.post("/api/repositories/org/repo/sync", json={}).json() == {
        "queued": 0
    }
    monkeypatch.setattr(a, "pages", pages)
    assert len(queued) == 1
    a.run_job.run(queued[0])
    a.run_job.run(queued[0])
    assert (
        len(posts) == 1
        and posts[0]["commit_id"] == sha
        and "Mutable default" in posts[0]["body"]
    )
    monkeypatch.setenv("WEBHOOK_SECRET", "")
    job = client.get("/api/jobs").json()["jobs"][0]
    assert (
        client.post(
            "/api/reviews/" + job["review_id"] + "/publish", json={}
        ).status_code
        == 409
    )
    sha = "e" * 40
    assert (
        client.post(
            "/api/reviews/" + job["review_id"] + "/publish", json={}
        ).status_code
        == 409
    )


def test_nested_branches():
    assert (
        list(complexity("def f(x):\n" + "    if x: pass\n" * 10, "a.py"))[0]["line"]
        == 1
    )
