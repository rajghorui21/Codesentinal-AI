import unittest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.analyzer import analyze


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)

    def test_findings(self):
        issues, _ = analyze("def avg(items=[]):\n    return sum(items) / len(items)\n")
        self.assertTrue(
            {"mutable-default", "division-by-length"}.issubset(
                {i["rule"] for i in issues}
            )
        )

    def test_syntax_error(self):
        issues, _ = analyze("def broken(:")
        self.assertEqual(issues[0]["rule"], "syntax")

    def test_source_is_not_executed(self):
        issues, _ = analyze('raise RuntimeError("must never run")\n')
        self.assertIsInstance(issues, list)

    def test_review_is_persisted(self):
        response = self.client.post(
            "/api/reviews", json={"code": "def identity(value):\n    return value\n"}
        )
        self.assertEqual(response.status_code, 200)
        review = response.json()
        self.assertFalse(review["demo"])
        saved = self.client.get("/api/reviews/" + review["id"])
        self.assertEqual(saved.json(), review)

    def test_ai_requires_consent(self):
        response = self.client.post(
            "/api/reviews", json={"code": "print(1)", "use_ai": True}
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("consent", response.json()["detail"])

    def test_empty_code_rejected(self):
        self.assertEqual(self.client.post("/api/reviews", json={}).status_code, 400)

    def test_oversized_input_rejected(self):
        self.assertEqual(
            self.client.post("/api/reviews", json={"code": "x" * 100001}).status_code,
            422,
        )

    def test_repository_path_rejected(self):
        self.assertEqual(
            self.client.post(
                "/api/reviews", json={"repository": "../../secret", "pull_number": 1}
            ).status_code,
            400,
        )

    def test_missing_review(self):
        self.assertEqual(
            self.client.get("/api/reviews/does-not-exist").status_code, 404
        )


if __name__ == "__main__":
    unittest.main()


def test_real_tools_ignore_inherited_pythonpath(tmp_path, monkeypatch):
    (tmp_path / "bandit.py").write_text("raise RuntimeError('shadowed')")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    _, tools = analyze("def identity(item):\n    return item\n")
    assert {"Bandit", "Ruff"}.issubset(tools)


def test_tool_failure_never_reports_clean(monkeypatch):
    from backend.app import analyzer

    def failed(*args):
        raise ValueError("invalid response")

    monkeypatch.setattr(analyzer, "tool_report", failed)
    result = TestClient(app).post("/api/reviews", json={"code": "value=42"}).json()
    assert result["status"] == "Partial"
    assert any("Bandit unavailable" in x for x in result["incomplete"])
