"""Bounded static analysis. Submitted code is parsed, never imported or executed."""

import ast
import json
import logging
import os
import sys
import subprocess
import tempfile
from pathlib import Path


def tool_report(tool: str, args: list[str], path: Path) -> list[dict]:
    """Use the backend's installed versions, even with no activated shell."""
    inherited = {
        "SYSTEMROOT",
        "WINDIR",
        "PATH",
        "TEMP",
        "TMP",
        "TMPDIR",
        "LANG",
        "LC_ALL",
    }
    result = subprocess.run(
        [sys.executable, "-I", "-X", "utf8", "-m", tool, *args, str(path)],
        cwd=path.parent,
        env={k: v for k, v in os.environ.items() if k.upper() in inherited},
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=30,
    )
    if result.returncode not in (0, 1):
        raise ValueError(f"unexpected exit status {result.returncode}")
    payload = json.loads(result.stdout)
    if tool == "bandit":
        if not isinstance(payload, dict) or payload.get("errors"):
            raise ValueError("incomplete Bandit report")
        payload = payload.get("results")
    if not isinstance(payload, list) or any(
        not isinstance(row, dict) for row in payload
    ):
        raise ValueError("invalid report")
    if result.returncode and not payload:
        raise ValueError("nonzero exit without findings")
    return payload


def analyze(code: str, filename: str = "snippet.py") -> tuple[list[dict], list[str]]:
    issues, engines = [], ["Python AST"]

    def add(line, title, severity, category, suggestion, rule):
        issues.append(
            dict(
                line=line,
                title=title,
                severity=severity,
                category=category,
                suggestion=suggestion,
                file=filename,
                rule=rule,
                source="Python AST",
            )
        )

    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        add(
            exc.lineno or 1,
            str(exc.msg),
            "High",
            "Bug",
            "Correct the syntax before merging.",
            "syntax",
        )
        return issues, engines
    # Recognize a dominating empty-input guard immediately before a return.
    guarded = set()
    for parent in ast.walk(tree):
        body = getattr(parent, "body", None)
        if not isinstance(body, list):
            continue
        for guard, ret in zip(body, body[1:]):
            if (
                isinstance(guard, ast.If)
                and not guard.orelse
                and isinstance(guard.test, ast.UnaryOp)
                and isinstance(guard.test.op, ast.Not)
                and isinstance(guard.test.operand, ast.Name)
                and isinstance(guard.body[0], (ast.Raise, ast.Return))
                and isinstance(ret, ast.Return)
                and isinstance(ret.value, ast.BinOp)
                and isinstance(ret.value.right, ast.Call)
                and len(ret.value.right.args) == 1
                and isinstance(ret.value.right.args[0], ast.Name)
                and ret.value.right.args[0].id == guard.test.operand.id
            ):
                guarded.add(ret.value)
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.IfExp)
            and isinstance(node.test, ast.UnaryOp)
            and isinstance(node.test.op, ast.Not)
            and isinstance(node.test.operand, ast.Name)
            and isinstance(node.body, ast.Subscript)
            and isinstance(node.body.value, ast.Name)
            and node.body.value.id == node.test.operand.id
            and isinstance(node.body.slice, ast.Constant)
            and node.body.slice.value == 0
        ):
            add(
                node.lineno,
                "Indexing a possibly empty collection",
                "Medium",
                "Bug",
                "Check that the collection is nonempty before indexing.",
                "empty-index",
            )
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Name)
            and node.func.id in ("eval", "exec")
        ):
            add(
                node.lineno,
                "Dynamic code execution",
                "Critical",
                "Security",
                "Replace dynamic execution with explicit operations or a safe data parser.",
                "dynamic-execution",
            )
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            if any(
                isinstance(d, (ast.List, ast.Dict, ast.Set))
                for d in [*node.args.defaults, *node.args.kw_defaults]
                if d is not None
            ):
                add(
                    node.lineno,
                    "Mutable default argument",
                    "Medium",
                    "Bug",
                    "Use None as the default and initialize a fresh collection inside the function.",
                    "mutable-default",
                )
            if (node.end_lineno or node.lineno) - node.lineno > 50:
                add(
                    node.lineno,
                    "Function is difficult to maintain",
                    "Low",
                    "Quality",
                    "Split this function into smaller, focused functions.",
                    "long-function",
                )
        if isinstance(node, ast.ExceptHandler) and node.type is None:
            add(
                node.lineno,
                "Bare except hides unexpected failures",
                "Medium",
                "Quality",
                "Catch a specific exception type and preserve useful error context.",
                "bare-except",
            )
        if (
            isinstance(node, ast.BinOp)
            and node not in guarded
            and isinstance(node.op, ast.Div)
            and isinstance(node.right, ast.Call)
            and isinstance(node.right.func, ast.Name)
            and node.right.func.id == "len"
        ):
            # A potential finding, not a claim that every path is unsafe.
            add(
                node.lineno,
                "Potential division by zero",
                "Medium",
                "Bug",
                "Ensure the collection cannot be empty on this path before dividing by its length.",
                "division-by-length",
            )
    with tempfile.TemporaryDirectory(prefix="codesentinel-") as directory:
        path = Path(directory) / "snippet.py"
        path.write_text(code, encoding="utf-8")
        for executable, arguments in [
            ("ruff", ["check", "--isolated", "--no-cache", "--output-format", "json"]),
            ("bandit", ["-f", "json", "-q"]),
        ]:
            try:
                payload = tool_report(executable, arguments, path)
                engines.append(executable.title())
                for item in payload:
                    issues.append(
                        dict(
                            file=filename,
                            line=item.get("location", {}).get(
                                "row", item.get("line_number", 1)
                            ),
                            title=item.get(
                                "message",
                                item.get("issue_text", "Static analysis finding"),
                            ),
                            severity={
                                "HIGH": "High",
                                "MEDIUM": "Medium",
                                "LOW": "Low",
                            }.get(item.get("issue_severity"), "Low"),
                            category="Quality" if executable == "ruff" else "Security",
                            suggestion=item.get("fix", {}).get(
                                "message",
                                "Inspect the flagged code and follow the analyzer rule guidance.",
                            )
                            if item.get("fix")
                            else "Inspect the flagged code and follow the analyzer rule guidance.",
                            rule=item.get("code", item.get("test_id")),
                            source=executable.title(),
                        )
                    )
            except (subprocess.TimeoutExpired, ValueError, OSError) as exc:
                logging.getLogger(__name__).warning(
                    "%s failed (%s)", executable, type(exc).__name__
                )
                engines.append(f"{executable.title()} unavailable")
    unique = {(i["file"], i["line"], i["rule"], i["title"]): i for i in issues}
    return sorted(
        unique.values(),
        key=lambda i: ["Critical", "High", "Medium", "Low"].index(i["severity"]),
    ), engines
