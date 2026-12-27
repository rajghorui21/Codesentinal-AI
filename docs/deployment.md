# Running CodeSentinel

Use Python 3.12 and Node 22. The built frontend and API share a single origin. For a local demonstration, leave the integration settings empty. SQLite initializes itself. To upgrade an existing database, back it up, set DATABASE_URL and run `python -m alembic upgrade head`. Revision 001 keeps existing review rows. Downgrading drops job, connection and publication history.

## Local Docker deployment

Follow [the setup guide](setup.md) for Windows, including optional polling. The Docker service is bound to 127.0.0.1 on port 8160. The API serves the frontend and runs Alembic migrations at startup. PostgreSQL and Redis use private networking and named volumes. The single worker runs a Celery Beat scheduler. Keep one scheduler instance if you scale workers.

## Optional Linux server with HTTPS

1. Select a Linux Docker host and point the intended domain to that host. Allow HTTP and HTTPS on ports 80 and 443. Use a private checkout with Docker Compose v2 and Python 3 installed. Leave secrets, database files and local virtual environments outside the checkout you transfer.
2. On that host run `python3 scripts/configure.py init`. It generates random database and session secrets. Configure the GitHub App using [the setup guide](setup.md) with the HTTPS origin instead of localhost. Use exactly the same HTTPS origin without a path or trailing slash for PUBLIC_URL and the GitHub Homepage. Append `/auth/callback` for the callback.
3. For immediate events activate GitHub webhooks, set the URL to the origin plus `/api/webhooks/github`, keep SSL verification enabled and subscribe to Pull requests. Generate an independent high-entropy webhook secret in your password manager. Enter the same secret in GitHub and the setup helper. Leave polling disabled if using webhooks alone.
4. Run `python3 scripts/configure.py github` and optionally `python3 scripts/configure.py openai`. Use the target's paths and settings. Run `sh scripts/deploy.sh`. The script validates Compose, starts the local services, checks that anonymous review access returns 401, then starts Caddy. This last command is for a server that should accept external traffic.
5. Check `https://YOUR-DOMAIN/api/ready` and verify that signed-out visits to `/api/reviews` return HTTP 401. Sign in as the configured numeric owner, choose Repositories and click **Connect repository**. Test delivery with a PR. Check `docker compose logs app worker` for errors. GitHub OAuth verifies identity. The session expires in eight hours. The server discards the user access token after profile lookup.
6. Back up PostgreSQL before schema upgrades. Repeat the deployment script after source changes. Keep the private .env and database volume together across upgrades.

7. Keep AUTO_PUBLISH=false for manual confirmation. Setting it to true allows the worker to send GitHub COMMENT reviews on connected repositories after successful automatic analysis. It never merges, approves or commits changes. A publication reserves its review ID before the request. After a timeout, retry manually from the dashboard. CodeSentinel first looks for the same review marker and commit on GitHub. Check the PR before retrying a historical review that predates publication markers. Scheduled recovery checks failed jobs and expired worker leases. See [review controls](controls.md).

## Architecture

```mermaid
flowchart LR
    UI[React dashboard] --> API[FastAPI]
    API --> Auth[GitHub OAuth]
    API --> DB[(PostgreSQL)]
    GH[GitHub App] -->|signed event| API
    API --> Redis --> Worker[Celery]
    Scheduler[Celery Beat] -->|optional polling| Redis
    Worker --> DB
    Worker -->|PR files and optional comment| GH
    API -->|manual consent| Model[OpenAI or Ollama]
    Worker -->|authorized repositories only| Model
```

```mermaid
erDiagram
    REPOSITORIES ||--o{ JOBS : triggers
    JOBS o|--o| REVIEWS : creates
    REVIEWS ||--o| PUBLICATIONS : reserves
    REPOSITORIES {
        string name PK
        string github_id UK
        string installation
    }
    JOBS {
        string id PK
        string repository FK
        integer number
        string sha
        string status
        string review_id FK
    }
    REVIEWS {
        string id PK
        text payload
    }
    PUBLICATIONS {
        string review_id PK
        string status
        text url
    }
```

The payload contains review metadata and findings. Raw source is not saved as a field. Findings and external model output may quote source. Protect database backups accordingly. This design supports a shared workspace with one installation per deployment. Containers limit memory and CPU. The worker still holds application credentials and shares a trust boundary with the API.
