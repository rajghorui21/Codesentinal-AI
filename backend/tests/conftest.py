import os, tempfile
from pathlib import Path
from dotenv import load_dotenv
from uuid import uuid4

for key in [
    "PUBLIC_URL",
    "AUTO_AI_REPO_IDS",
    "AI_PROVIDER",
    "AI_IMPORT_CONTEXT",
    "OLLAMA_HOST",
    "WEBHOOK_SECRET",
    "SESSION_SECRET",
    "OPENAI_API_KEY",
    "AUTO_PUBLISH",
    "POLL_OPEN_PRS",
    "REDIS_URL",
]:
    os.environ[key] = ""
for key in [
    "OWNER_ID",
    "CLIENT_ID",
    "CLIENT_SECRET",
    "APP_ID",
    "INSTALLATION_ID",
    "TOKEN",
    "PRIVATE_KEY",
    "PRIVATE_KEY_BASE64",
]:
    os.environ["GITHUB_" + key] = ""
os.environ["DATABASE_URL"] = (
    "sqlite:///" + (Path(tempfile.gettempdir()) / f"{uuid4()}.db").as_posix()
)
