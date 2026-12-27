# CodeSentinel AI

Review code snippets, default branches and pull requests from a private dashboard. Python has full static checks. JavaScript, TypeScript, JSX, TSX and Java have syntax and branch complexity checks. The dashboard starts with labeled sample activity when the local database is empty. Click **New review** to analyze the included Python example. The first real result switches the workspace to saved history.

[GitHub and OpenAI setup](docs/setup.md) · [Demo video](docs/demo.mp4) · [Review screenshot](docs/screenshots/review.png) · [Deployment and architecture](docs/deployment.md)

![Sample dashboard](docs/screenshots/dashboard.png)

## Docker on this Windows PC

Open [the dashboard](http://127.0.0.1:8160) or [API documentation](http://127.0.0.1:8160/docs). Docker Engine and Compose run inside Ubuntu on WSL 2. The stack includes PostgreSQL, Redis, a Celery worker with a scheduler, and the API with the built frontend. After a reboot use the launcher in PowerShell.

```powershell
.\scripts\stack.ps1 start
.\scripts\stack.ps1 status
```

Follow [the configuration guide](docs/setup.md) to enable GitHub login, PR polling and OpenAI. To apply settings run `.\scripts\stack.ps1 restart`. Use `.\scripts\stack.ps1 update` to rebuild or `.\scripts\stack.ps1 stop` to stop services. On a fresh machine with Docker Compose use `python scripts/configure.py init` then `docker compose up -d --build --wait`. Keep the generated database password unchanged for an existing volume.

## Development without Docker

Use Python 3.12 and Node 22. From PowerShell in the project root, run the following commands.

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
npm ci
npm run build
python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000 or [Swagger](http://127.0.0.1:8000/docs). For live frontend edits run `npm run dev` in a second terminal. Vite proxies API and login requests to port 8000. The frontend uses React, TypeScript, Tailwind utilities and existing custom CSS.

SQLite is the default for this development mode. Redis and the worker require separate processes. Use the Docker stack for automation. Local mode has no login and must remain on loopback. Use the [deployment guide](docs/deployment.md) for GitHub OAuth, installation credentials, signed events, PostgreSQL, migrations, Redis, Celery and publishing.

## What gets reviewed

- Manual and automatic reviews share the same engine. Python uses AST, Tree-sitter, Ruff and Bandit. Other supported languages use Tree-sitter. A process-local cache stores up to 128 small successful static results keyed by path, content digest and branch threshold.
- Reviews of pull requests analyze complete changed files at a pinned commit. Results focus on added lines. Missing or truncated patches produce a partial report covering the full file. Pure renames produce no new findings. A worker skips PRs without eligible files.
- Branch reviews support up to 100 source files. Manual PR reviews accept up to 20. Automatic PR reviews record overflow as skipped. Files are limited to 100 KB each and 500 KB per review. Skips and unavailable checks are visible in the report.
- Use GitHub App polling or signed webhooks. The worker deduplicates repository, PR and commit, retries failed or stale jobs up to four total attempts and checks the head before publishing. A review can include 30 findings and 10 inline comments on added lines. Confirm publishing in the dashboard unless you explicitly configure automatic publishing.
- AI is optional. Choose OpenAI or local Ollama. Manual reviews require consent. Automatic AI requires an explicit list of numeric repository IDs. An optional retrieval step can include related Python signatures from the same commit. AI failures preserve static findings in a partial report.
- The dashboard loads 50 reviews initially. Use **All time** and **Load older reviews** for older history. Reports and dashboard metrics reflect the loaded selection. The quality score is a heuristic. Use the authenticated API at /api/analytics for workspace totals and /api/jobs for job counts.
- The dependency workflow checks the project's own Python requirements and npm production dependencies on changes, on a weekly schedule or by manual dispatch. The dashboard reads existing Dependabot alerts for connected repositories with appropriate permission.

See [review controls](docs/controls.md) for AI consent, operation and configuration.

## Checks and evaluation

```powershell
python -m pytest backend/tests -q
python -m alembic upgrade head
python -m alembic check
python -m evaluation.evaluate
npx playwright install chromium
npx playwright test
```

Playwright uses installed Edge on Windows and Chromium on Linux. Build the frontend first. It records a real local snippet review in a temporary workspace. The GitHub and OpenAI tests use simulated responses. CI also starts the Compose stack and checks worker connectivity.

In one local run, the static engine classified 14 of 16 synthetic examples correctly. Seven true positives, seven true negatives, one false positive and one miss gave precision, recall and F1 of 0.875 each. The examples include regression cases used in development. This small benchmark scores whether a snippet produced any finding. It cannot establish real-world accuracy. With a configured OpenAI project, python -m evaluation.evaluate --include-openai makes 32 billable requests for model-only and combined results. The default run makes none.

## Limits

One installation per deployment. Optional additional owners share full workspace access. Reports use JSON text with relational job and publication records. The hosted option needs your own domain, server and secrets. The CI workflow runs tests and container checks without deploying to your computer.
