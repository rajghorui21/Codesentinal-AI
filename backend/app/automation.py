import asyncio, base64, hashlib, hmac, json, re, time
from datetime import datetime, timezone
from uuid import uuid4
from celery import Celery
from fastapi import APIRouter, Request, HTTPException
from sqlalchemy.exc import IntegrityError
from .database import Job, Repository, Publication, Review, session
from .github import github, pages
from .auth import setting
from .quality import supported
from .engine import added_lines, review_files
from sqlalchemy import or_, and_, func
from .integrations import connected_repo

router = APIRouter()
queue = Celery("reviews", broker=setting("REDIS_URL") or "redis://localhost:6379/0")
queue.conf.update(
    task_ignore_result=True,
    task_time_limit=300,
    worker_prefetch_multiplier=1,
    accept_content=["json"],
)


@router.post("/api/repositories/connect")
async def connect(body: dict):
    name = body.get("name", "")
    if not isinstance(name, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", name):
        raise HTTPException(400, "Expected owner/repository")
    repo = await github("/repos/" + name)
    if not setting("GITHUB_APP_ID") and not repo.get("permissions", {}).get("admin"):
        raise HTTPException(403, "Repository admin access required")
    with session() as db:
        db.merge(
            Repository(
                name=repo["full_name"],
                github_id=str(repo["id"]),
                installation=setting("GITHUB_INSTALLATION_ID"),
            )
        )
        db.commit()
    return {"name": repo["full_name"]}


@router.get("/api/jobs")
def jobs():
    with session() as db:
        return dict(
            connected=[r.name for r in db.query(Repository)],
            counts={
                status: count
                for status, count in db.query(Job.status, func.count()).group_by(
                    Job.status
                )
            },
            jobs=[
                dict(
                    id=j.id,
                    repository=j.repository,
                    number=j.number,
                    status=j.status,
                    attempts=j.attempts,
                    review_id=j.review_id,
                )
                for j in db.query(Job).order_by(Job.updated.desc()).limit(100)
            ],
        )


@router.post("/api/webhooks/github", status_code=202)
async def webhook(request: Request):
    key = setting("WEBHOOK_SECRET")
    if not key:
        raise HTTPException(503, "Webhooks disabled")
    raw = await request.body()
    signature = "sha256=" + hmac.new(key.encode(), raw, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(
        signature.encode(), request.headers.get("x-hub-signature-256", "").encode()
    ):
        raise HTTPException(401, "Invalid signature")
    try:
        data = json.loads(raw)
        if request.headers.get("x-github-event") != "pull_request" or data[
            "action"
        ] not in ("opened", "reopened", "synchronize", "ready_for_review"):
            return {"status": "ignored"}
        if data["pull_request"].get("draft"):
            return {"status": "ignored"}
        repo = data["repository"]
        name = repo["full_name"]
        number = int(data["number"])
        sha = data["pull_request"]["head"]["sha"]
        if not re.fullmatch("[a-f0-9]{40}", sha) or number < 1:
            raise ValueError
    except (KeyError, ValueError, TypeError):
        raise HTTPException(400, "Malformed event")
    return await enqueue(
        repo, number, sha, str(data.get("installation", {}).get("id", "")), retry=True
    )


async def enqueue(repo, number, sha, installation, retry=False):
    name = repo["full_name"]
    identity = hashlib.sha256(f"{repo['id']}/{number}/{sha}".encode()).hexdigest()
    with session() as db:
        saved = db.get(Repository, name)
        if (
            not saved
            or saved.github_id != str(repo["id"])
            or saved.installation != installation
            or installation != setting("GITHUB_INSTALLATION_ID")
        ):
            raise HTTPException(403, "Repository is not connected")
        db.add(
            Job(
                id=identity,
                repository=name,
                number=number,
                sha=sha,
                status="queued",
                updated=int(time.time()),
                attempts=1,
            )
        )
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if (
                not db.query(Job)
                .filter(
                    Job.id == identity,
                    Job.attempts < 4,
                    or_(
                        Job.status == "dispatch failed",
                        and_(
                            Job.status == "failed",
                            Job.updated <= int(time.time()) - (0 if retry else 120),
                        ),
                        and_(
                            Job.status.in_(["queued", "running"]),
                            Job.updated < int(time.time()) - 900,
                        ),
                    ),
                )
                .update(
                    {
                        "status": "queued",
                        "attempts": Job.attempts + 1,
                        "updated": int(time.time()),
                    }
                )
            ):
                return {"status": "duplicate"}
            db.commit()
    try:
        await asyncio.to_thread(run_job.delay, identity)
    except Exception:
        set_status(identity, "dispatch failed")
        raise HTTPException(503, "Queue unavailable. Redeliver this event.")
    return {"status": "queued", "id": identity}


async def check_open(name):
    repo = await connected_repo(name)
    queued = 0
    async for pr in pages("/repos/" + name + "/pulls"):
        if pr.get("draft") or pr.get("state") != "open":
            continue
        result = await enqueue(
            repo, pr["number"], pr["head"]["sha"], setting("GITHUB_INSTALLATION_ID")
        )
        queued += result["status"] == "queued"
        if queued >= 10:
            break
    return {"queued": queued}


@router.post("/api/repositories/{owner}/{repo}/sync")
async def sync(owner: str, repo: str):
    return await check_open(owner + "/" + repo)


@queue.task
def poll_repositories():
    if setting("POLL_OPEN_PRS") != "true":
        return
    with session() as db:
        names = [
            r.name
            for r in db.query(Repository).filter_by(
                installation=setting("GITHUB_INSTALLATION_ID")
            )
        ]
    for name in names:
        poll_one.delay(name)


@queue.task
def poll_one(name):
    if setting("POLL_OPEN_PRS") == "true":
        asyncio.run(check_open(name))


@queue.task
def recover_jobs():
    # Webhook-only installations also need retries when a worker stops.
    with session() as db:
        now = int(time.time())
        rows = (
            db.query(Job, Repository)
            .join(Repository)
            .filter(
                Job.attempts < 4,
                Repository.installation == setting("GITHUB_INSTALLATION_ID"),
                or_(
                    and_(
                        Job.status.in_(["dispatch failed", "failed"]),
                        Job.updated <= now - 120,
                    ),
                    and_(
                        Job.status.in_(["queued", "running"]), Job.updated < now - 900
                    ),
                ),
            )
            .limit(25)
            .all()
        )
    for job, repo in rows:
        asyncio.run(
            enqueue(
                {"full_name": repo.name, "id": repo.github_id},
                job.number,
                job.sha,
                repo.installation,
            )
        )


queue.conf.beat_schedule = {
    "retry-stale-reviews": {
        "task": recover_jobs.name,
        "schedule": 300,
        "options": {"expires": 290},
    }
}
if setting("POLL_OPEN_PRS") == "true":
    queue.conf.beat_schedule |= {
        "poll-pr-heads": {
            "task": poll_repositories.name,
            "schedule": 300.0,
            "options": {"expires": 290},
        }
    }


def set_status(identity, status):
    with session() as db:
        job = db.get(Job, identity)
        job.status = status
        job.updated = int(time.time())
        db.commit()


async def snapshot(job):
    started = time.monotonic()
    path = f"/repos/{job.repository}"
    pull = f"{path}/pulls/{job.number}"
    pr = await github(pull)
    with session() as db:
        saved = db.get(Repository, job.repository)
        if (
            not saved
            or saved.installation != setting("GITHUB_INSTALLATION_ID")
            or saved.github_id != str(pr["base"]["repo"]["id"])
        ):
            return None
    if pr["head"]["sha"] != job.sha or pr["state"] != "open" or pr.get("draft"):
        return None
    files = []
    total = 0
    changes, skipped = {}, []
    count = 0
    async for item in pages(pull + "/files"):
        count += 1
        file = item["filename"]
        if not supported(file) or item["status"] == "removed":
            continue
        if len(files) >= 20:
            skipped.append(file)
            continue
        blob = await github(path + "/git/blobs/" + item["sha"])
        if blob["size"] > 100000 or total + blob["size"] > 500000:
            skipped.append(file)
            continue
        try:
            code = base64.b64decode(blob["content"], validate=False).decode()
        except (UnicodeError, ValueError):
            skipped.append(file)
            continue
        total += blob["size"]
        changes[file] = added_lines(item)
        files.append((file, code))
    if count != pr["changed_files"]:
        raise ValueError("Incomplete file list")
    if (await github(pull))["head"]["sha"] != job.sha:
        return None
    # A repository name can be reused. Consent follows the numeric ID only.
    consent_ids = {
        s.strip()
        for s in setting("AUTO_AI_REPO_IDS").split(",")
        if s.strip().isdecimal()
    }
    analysis = await review_files(
        files,
        changes=changes,
        skipped=skipped,
        use_ai=str(pr["base"]["repo"]["id"]) in consent_ids,
        origin=(job.repository, job.sha),
    )
    latest = await github(pull)
    if (
        latest["head"]["sha"] != job.sha
        or latest["state"] != "open"
        or latest.get("draft")
    ):
        return None
    return dict(
        id=str(uuid4()),
        repository=job.repository,
        number=job.number,
        sha=job.sha,
        title=pr["title"],
        created_at=datetime.now(timezone.utc).isoformat(),
        **analysis,
        demo=False,
        automatic=True,
        latency_ms=round((time.monotonic() - started) * 1000),
    )


@queue.task
def run_job(identity):
    with session() as db:
        if (
            not db.query(Job)
            .filter_by(id=identity, status="queued")
            .update({"status": "running", "updated": int(time.time())})
        ):
            return
        db.commit()
        job = db.get(Job, identity)
    try:
        result = asyncio.run(snapshot(job))
        if not result:
            set_status(identity, "superseded")
            return
        with session() as db:
            db.add(Review(id=result["id"], payload=json.dumps(result)))
            db.flush()
            job = db.get(Job, identity)
            job.status = "complete" if result["files"] else "skipped"
            job.review_id = result["id"]
            db.commit()
    except Exception:
        set_status(identity, "failed")
        raise
    if result["files"] and setting("AUTO_PUBLISH") == "true":
        try:
            asyncio.run(publish(result["id"]))
        except Exception:
            set_status(identity, "check publication")
            raise


@router.post("/api/reviews/{review_id}/publish")
async def publish(review_id: str):
    with session() as db:
        row = db.get(Review, review_id)
        if not row:
            raise HTTPException(404, "Review not found")
        report = json.loads(row.payload)
        name = report["repository"]
        if (
            not report.get("files")
            or not report.get("sha")
            or not report.get("number")
            or not db.get(Repository, name)
        ):
            raise HTTPException(
                400, "Connect the repository and use a commit-specific PR review"
            )
        path = f"/repos/{name}/pulls/{report['number']}"
        pr = await github(path)
        saved = db.get(Repository, name)
        if saved.github_id != str(
            pr["base"]["repo"]["id"]
        ) or saved.installation != setting("GITHUB_INSTALLATION_ID"):
            raise HTTPException(409, "Repository connection changed. Reconnect first.")
        if pr["head"]["sha"] != report["sha"] or pr["state"] != "open":
            raise HTTPException(409, "PR changed or closed. Review again.")
        marker = f"<!-- codesentinel:{review_id} -->"
        previous = db.get(Publication, review_id)
        if previous:
            if previous.status == "published":
                raise HTTPException(409, "Already published.")
            if previous.status == "sending" and previous.updated > time.time() - 180:
                raise HTTPException(409, "Publication is in progress.")
            # A timeout may occur after GitHub recorded the review. Reconcile first.
            async for remote in pages(path + "/reviews"):
                if (
                    marker in (remote.get("body") or "")
                    and remote.get("commit_id") == report["sha"]
                ):
                    previous.url = remote["html_url"]
                    previous.status = "published"
                    db.commit()
                    return {"url": previous.url}
            if (
                not db.query(Publication)
                .filter_by(
                    review_id=review_id,
                    status=previous.status,
                    updated=previous.updated,
                )
                .update({"status": "sending", "updated": int(time.time())})
            ):
                raise HTTPException(409, "Publication already being retried.")
        else:
            db.add(
                Publication(
                    review_id=review_id, status="sending", updated=int(time.time())
                )
            )
        try:
            db.commit()
        except IntegrityError:
            raise HTTPException(409, "Already submitted. Check GitHub before retrying.")
    lines = [
        marker,
        "### CodeSentinel AI · Code review",
        f"{report['files']} files checked, {len(report['issues'])} findings.",
    ]
    comments = []
    for issue in report["issues"][:30]:
        detail = f"{issue['file']}:{issue['line']} [{issue['severity']}] {issue['title']} — {issue['suggestion']}"
        summary = "    " + " ".join(detail.split())[:800].replace("@", "＠")
        lines.append(summary)
        if issue.get("inline") and len(comments) < 10:
            comments.append(
                dict(path=issue["file"], line=issue["line"], side="RIGHT", body=summary)
            )
    if report.get("incomplete"):
        lines.append(
            "Some checks did not complete. See the private dashboard for details."
        )
    if report.get("skipped"):
        lines.append(f"{len(report['skipped'])} files skipped.")
    if len(report["issues"]) > 30:
        lines.append("Showing the first 30 findings.")
    payload = dict(event="COMMENT", commit_id=report["sha"], body="\n\n".join(lines))
    if comments:
        payload["comments"] = comments
    try:
        response = await github(path + "/reviews", method="POST", json=payload)
        url = response["html_url"]
    except Exception:
        with session() as db:
            db.get(Publication, review_id).status = "uncertain"
            db.commit()
        raise
    with session() as db:
        entry = db.get(Publication, review_id)
        entry.status = "published"
        entry.url = url
        db.commit()
        return {"url": entry.url}
