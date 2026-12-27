import base64
import httpx
from fastapi.testclient import TestClient
from backend.app import automation, integrations, main
from backend.app.database import session, Repository


def test_connected_repository_flow(monkeypatch):
    client = TestClient(main.app)
    name = "team/sample"
    sha = "c" * 40

    def repo_meta():
        return dict(
            id=76, full_name=name, permissions={"admin": True}, default_branch="main"
        )

    async def api(path, **kwargs):
        if path.endswith("/dependabot/alerts"):
            assert kwargs["params"]["state"] == "open"
            return [
                dict(
                    number=11,
                    dependency=dict(
                        manifest_path="requirements.txt",
                        package=dict(name="sample", ecosystem="pip"),
                    ),
                    security_vulnerability=dict(
                        severity="low", first_patched_version=dict(identifier="1.1")
                    ),
                )
            ]
        if path.endswith("/commits/main"):
            return dict(sha=sha, commit=dict(tree=dict(sha="a" * 40)))
        if "/git/trees/" in path:
            return dict(
                truncated=False,
                tree=[
                    dict(
                        path="main.py",
                        mode="100644",
                        type="blob",
                        sha="b" * 40,
                        size=15,
                    ),
                    dict(
                        path="link.py",
                        mode="120000",
                        type="blob",
                        sha="d" * 40,
                        size=11,
                    ),
                ],
            )
        if "/git/blobs/" in path:
            assert path.endswith("b" * 40)
            return dict(content=base64.b64encode(b"def f(x=[]): pass").decode())
        assert path == "/repos/" + name
        return repo_meta()

    for m in (integrations, automation, main):
        monkeypatch.setattr(m, "github", api)
    endpoint = "/api/repositories/" + name + "/dependencies"
    assert client.get(endpoint).status_code == 403
    client.post("/api/repositories/connect", json={"name": name}).raise_for_status()
    result = client.get(endpoint).json()
    assert result["counts"] == {"low": 1}
    assert result["alerts"][0]["patched"] == "1.1"
    response = client.post(
        "/api/reviews", json=dict(repository=name, repository_review=True)
    )
    response.raise_for_status()
    report = response.json()
    assert report["sha"] == sha and report["files"] == 1 and not report["number"]
    assert report["issues"][0]["file"] == "main.py"
    path = "/api/reviews/" + report["id"]
    assert client.post(path + "/feedback/0", json={"accepted": True}).is_success
    assert client.get(path).json()["issues"][0]["accepted"]
    assert (
        client.post(path + "/feedback/-1", json={"accepted": True}).status_code == 404
    )
    assert client.post(path + "/publish", json={}).status_code == 400
    with session() as db:
        db.get(Repository, name).github_id = "987"
        db.commit()
    assert client.get(endpoint).status_code == 409


def test_owner_session(monkeypatch):
    for name, value in dict(
        GITHUB_OWNER_ID="1234",
        GITHUB_CLIENT_ID="client",
        GITHUB_CLIENT_SECRET="test-secret",
        SESSION_SECRET="z" * 48,
        PUBLIC_URL="https://app.example",
    ).items():
        monkeypatch.setenv(name, value)
    uid = 1234

    async def token(*args, **kw):
        return httpx.Response(200, json={"access_token": "temporary"})

    async def profile(*args, **kw):
        assert kw["headers"]["Authorization"] == "Bearer temporary"
        return httpx.Response(200, json={"id": uid})

    monkeypatch.setattr(httpx.AsyncClient, "post", token)
    monkeypatch.setattr(httpx.AsyncClient, "get", profile)
    client = TestClient(
        main.app, base_url="https://app.example", follow_redirects=False
    )

    def login():
        client.get("/auth/github")
        return client.get(
            "/auth/callback",
            params={"state": client.cookies["oauth_state"], "code": "mock-code"},
        )

    assert client.get("/api/ready").status_code == 200
    assert login().is_redirect
    assert client.get("/api/reviews").is_success
    assert (
        client.post(
            "/api/logout", headers={"origin": "https://other.example"}, json={}
        ).status_code
        == 403
    )
    assert client.post("/api/logout", json={}).is_success
    assert client.get("/api/reviews").status_code == 401
    uid = 5678
    assert login().status_code == 403
