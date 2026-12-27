"""One review policy for snippets, branches, manual PRs and Celery jobs."""

import asyncio
import hashlib
import os
import re
from collections import OrderedDict
from threading import Lock

from fastapi import HTTPException
from .analyzer import analyze
from .quality import complexity

_cache = OrderedDict()
_lock = Lock()
SEVERITY = ("Critical", "High", "Medium", "Low")
ALIASES = {
    "B006": "mutable-default",
    "B307": "dynamic-execution",
    "B102": "dynamic-execution",
    "E722": "bare-except",
}


def static_file(code, file):
    key = (file, hashlib.sha256(code.encode()).digest(), os.getenv("MAX_BRANCHES"))
    with _lock:
        if key in _cache:
            _cache.move_to_end(key)
            return _cache[key]
    issues, tools = analyze(code, file) if file.endswith(".py") else ([], [])
    issues.extend(complexity(code, file))
    tools.append("Tree-sitter")
    # Keep only metadata and findings. Never cache raw files or incomplete runs.
    if len(issues) <= 100 and not any(t.endswith(" unavailable") for t in tools):
        with _lock:
            _cache[key] = (issues, tools)
            while len(_cache) > 128:
                _cache.popitem(last=False)
    return issues, tools


def added_lines(item):
    """Return None when GitHub has omitted or truncated a patch."""
    if item.get("status") == "renamed" and item.get("changes") == 0:
        return set()
    patch = item.get("patch")
    if not patch:
        return None
    line = None
    result = set()
    for row in patch.split("\n"):
        hunk = re.match(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,\d+)? @@", row)
        if hunk:
            line = int(hunk.group(1))
        elif line is not None and row.startswith(("+", " ")):
            if row.startswith("+"):
                result.add(line)
            line += 1
    if line is None or len(result) != item.get("additions", len(result)):
        return None
    return result


def normalize(issues, changes):
    found = {}
    titles = set()
    for raw in issues:
        loc = (raw["file"], raw["line"])
        lines = changes.get(raw["file"])
        if lines is not None and raw["line"] not in lines:
            continue
        rule = raw["rule"]
        canonical = ALIASES.get(rule, rule)
        # Distinct messages on the same line (e.g. two unused imports) matter.
        title = raw["title"].casefold().strip()
        key = (*loc, canonical, "" if canonical in ALIASES.values() else title)
        if key in found or (*loc, title) in titles:
            continue
        found[key] = dict(raw, inline=lines is not None)
        titles.add((*loc, title))
    return sorted(
        found.values(),
        key=lambda x: (SEVERITY.index(x["severity"]), x["file"], x["line"]),
    )


async def review_files(files, *, changes=None, skipped=(), use_ai=False, origin=None):
    changes = changes or {}
    incomplete = [
        f"{file} · Patch unavailable. Findings cover the full file."
        for file, lines in changes.items()
        if lines is None
    ]
    issues, engines, usage = [], set(), {}
    for filename, code in files:
        try:
            findings, tools = await asyncio.to_thread(static_file, code, filename)
        except (RecursionError, ValueError, UnicodeError):
            incomplete.append(f"{filename} · Parser could not process this file.")
            continue
        issues.extend(findings)
        for tool in tools:
            if tool.endswith(" unavailable"):
                incomplete.append(f"{filename} · {tool}")
            else:
                engines.add(tool)
    issues = normalize(issues, changes)
    if use_ai and files:
        from .ai import suggest, configured

        try:
            if not configured():
                raise HTTPException(503, "AI provider is not configured.")
            context = []
            if origin and os.getenv("AI_IMPORT_CONTEXT") == "true":
                from .context import signatures

                context = await signatures(*origin, files)
            if context:
                extra, usage = await suggest(files, issues, context)
                usage["retrieved_signatures"] = len(context)
            else:
                extra, usage = await suggest(files, issues)
            issues = normalize(issues + extra, changes)
            engines.add("AI")
        except HTTPException as exc:
            incomplete.append("AI · " + str(exc.detail))
    if not files:
        status = "Skipped"
    elif incomplete or skipped:
        status = "Partial"
    elif any(i["severity"] in ("Critical", "High", "Medium") for i in issues):
        status = "Action needed"
    else:
        status = "Reviewed"
    return dict(
        issues=issues,
        engines=sorted(engines),
        status=status,
        files=len(files),
        skipped=list(skipped),
        incomplete=incomplete,
        usage=usage,
    )
