import json, httpx
from fastapi.testclient import TestClient
from backend.app.main import app


def test_ai_output(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "fixture")
    issue = dict(
        file="snippet.py",
        line=1,
        title="Unused value",
        category="Quality",
        severity="Low",
        suggestion="Remove unused binding",
        rule="unused",
    )

    async def post(*args, **kwargs):
        return httpx.Response(
            200,
            request=httpx.Request("POST", "https://example.com"),
            json=dict(
                usage={"total_tokens": 12},
                choices=[
                    dict(
                        message=dict(
                            content=json.dumps(
                                dict(issues=[issue, issue, dict(issue, line=100)])
                            )
                        )
                    )
                ],
            ),
        )

    monkeypatch.setattr(httpx.AsyncClient, "post", post)
    report = (
        TestClient(app)
        .post("/api/reviews", json=dict(code="x=1", consent=True, use_ai=True))
        .json()
    )
    assert report["usage"]["total_tokens"] == 12
    assert len([i for i in report["issues"] if i["source"] == "AI"]) == 1
