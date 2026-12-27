"""Operational status, connected repository maintenance and owner feedback."""

import json
from collections import Counter
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from .auth import setting
from .database import engine, Repository, Review, session
from .github import github

router = APIRouter()


@router.get("/api/ready")
def readiness():
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT id FROM jobs LIMIT 1"))
    except SQLAlchemyError:
        raise HTTPException(503, "Database is not ready") from None
    if setting("REDIS_URL") and engine.dialect.name == "postgresql":
        from redis import Redis, RedisError

        try:
            with Redis.from_url(
                setting("REDIS_URL"), socket_connect_timeout=2, socket_timeout=2
            ) as r:
                r.ping()
        except RedisError:
            raise HTTPException(503, "Queue is not ready") from None
    return {"status": "ready"}


async def connected_repo(name):
    with session() as db:
        repo = db.get(Repository, name)
        if not repo or repo.installation != setting("GITHUB_INSTALLATION_ID"):
            raise HTTPException(403, "Connect this repository first.")
    current = await github("/repos/" + name)
    if str(current["id"]) != repo.github_id:
        raise HTTPException(
            409, "Repository identity changed. Reconnect before continuing."
        )
    return current


@router.get("/api/repositories/{owner}/{repo}/dependencies")
async def dependencies(owner: str, repo: str):
    name = f"{owner}/{repo}"
    await connected_repo(name)
    alerts = []
    for page in range(1, 11):
        rows = await github(
            f"/repos/{name}/dependabot/alerts",
            params={"state": "open", "page": page, "per_page": 100},
        )
        for row in rows:
            package = row["dependency"]["package"]
            info = row.get("security_vulnerability") or {}
            alerts.append(
                dict(
                    number=row["number"],
                    package=package["name"],
                    ecosystem=package["ecosystem"],
                    manifest=row["dependency"].get("manifest_path"),
                    severity=info.get("severity", "unknown"),
                    patched=(info.get("first_patched_version") or {}).get("identifier"),
                )
            )
        if len(rows) < 100:
            break
    return dict(
        alerts=alerts,
        truncated=len(alerts) == 1000,
        counts=Counter(item["severity"] for item in alerts),
    )


class Feedback(BaseModel):
    accepted: bool


@router.post("/api/reviews/{review_id}/feedback/{index}")
def record_feedback(review_id: str, index: int, body: Feedback):
    with session() as db:
        row = db.get(Review, review_id, with_for_update=True)
        if row is None:
            raise HTTPException(404, "Review not found")
        data = json.loads(row.payload)
        if not 0 <= index < len(data["issues"]):
            raise HTTPException(404, "Finding not found")
        data["issues"][index]["accepted"] = body.accepted
        row.payload = json.dumps(data)
        db.commit()
    return data
