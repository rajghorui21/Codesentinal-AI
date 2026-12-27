"""Retrieve a bounded set of Python definition signatures at the PR head."""

import ast
import base64
from pathlib import PurePosixPath
from fastapi import HTTPException
import httpx
from .github import github


def targets(files):
    candidates = {}
    included = {path for path, _ in files}
    for path, code in files:
        if not path.endswith(".py"):
            continue
        try:
            tree = ast.parse(code)
        except (SyntaxError, ValueError, RecursionError):
            continue
        for node in ast.walk(tree):
            if (
                not isinstance(node, ast.ImportFrom)
                or not node.module
                or node.level > 1
            ):
                continue
            base = PurePosixPath(path).parent if node.level else PurePosixPath()
            candidate = str(base / (node.module.replace(".", "/") + ".py"))
            if candidate in included or not all(
                part.isidentifier() and part.isascii()
                for part in candidate[:-3].split("/")
            ):
                continue
            candidates.setdefault(candidate, set()).update(n.name for n in node.names)
    return list(candidates.items())[:5]


async def signatures(repo, sha, files):
    context = []
    for path, names in targets(files):
        try:
            item = await github(f"/repos/{repo}/contents/{path}", params={"ref": sha})
            if (
                not isinstance(item, dict)
                or item.get("type") != "file"
                or item.get("encoding") != "base64"
                or item.get("size", 100001) > 100000
            ):
                continue
            tree = ast.parse(base64.b64decode(item["content"]).decode())
            for node in tree.body:
                if (
                    isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name in names
                ):
                    # Include parameter names only. Defaults and function bodies stay local.
                    args = node.args
                    params = [
                        a.arg for a in args.posonlyargs + args.args + args.kwonlyargs
                    ]
                    context.append(
                        dict(
                            path=path,
                            symbol=node.name[:100],
                            parameters=[s[:80] for s in params[:20]],
                        )
                    )
                    if len(context) >= 20:
                        return context
        except (
            HTTPException,
            httpx.HTTPError,
            KeyError,
            ValueError,
            SyntaxError,
            RecursionError,
        ):
            continue
    return context
