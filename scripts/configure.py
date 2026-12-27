"""Configure a private workspace without passing secrets in command arguments."""

import argparse
import base64
import getpass
import os
from pathlib import Path
import re
import secrets
import tempfile
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
ENV = ROOT / ".env"


def init():
    if ENV.exists():
        print("Keeping existing .env")
        return
    content = (ROOT / ".env.example").read_text(encoding="utf8")
    for key in ("SESSION_SECRET", "POSTGRES_PASSWORD"):
        content = content.replace(key + "=\n", key + "=" + secrets.token_hex(32) + "\n")
    with open(
        os.open(ENV, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "w", encoding="utf8"
    ) as f:
        f.write(content)
    print("Created local .env with unique database and session secrets.")


def update(values):
    data = ENV.read_text(encoding="utf8")
    for key, val in values.items():
        if any(c in val for c in "\r\n'"):
            raise SystemExit(f"Invalid characters in {key}")
        line = f"{key}='{val}'"
        pattern = rf"^{key}=.*$"
        if re.search(pattern, data, re.M):
            data = re.sub(pattern, lambda _: line, data, flags=re.M)
        else:
            data += "\n" + line + "\n"
    with tempfile.NamedTemporaryFile(
        "w", dir=ROOT, encoding="utf8", prefix=".env.", delete=False
    ) as f:
        f.write(data)
    os.replace(f.name, ENV)
    print("Saved configuration. Recreate the app and worker to use the new settings.")


def required(label, hidden=False):
    value = (getpass.getpass if hidden else input)(label + " > ").strip()
    if not value:
        raise SystemExit("Value required. Existing configuration unchanged.")
    return value


def github():
    url = required("Dashboard origin, e.g. http://127.0.0.1:8160").rstrip("/")
    parsed = urlsplit(url)
    if (
        not parsed.hostname
        or parsed.username
        or parsed.password
        or parsed.path
        or parsed.query
        or parsed.fragment
        or not (
            parsed.scheme == "https"
            or (
                parsed.scheme == "http"
                and parsed.hostname in ("127.0.0.1", "localhost")
            )
        )
    ):
        raise SystemExit("Use an HTTPS origin or a local HTTP origin.")
    settings = {"PUBLIC_URL": url, "GITHUB_TOKEN": "", "GITHUB_PRIVATE_KEY": ""}
    for key in ("OWNER_ID", "APP_ID", "INSTALLATION_ID"):
        value = required("GitHub " + key)
        if not value.isdecimal():
            raise SystemExit("Expected a numeric ID.")
        settings["GITHUB_" + key] = value
    settings["GITHUB_CLIENT_ID"] = required("GitHub App client ID")
    settings["GITHUB_CLIENT_SECRET"] = required("Client secret", True)
    pem = Path(required("Path to GitHub App PEM").strip('"')).expanduser().read_bytes()
    if b"PRIVATE KEY-----" not in pem:
        raise SystemExit("Expected a PEM private key.")
    settings["GITHUB_PRIVATE_KEY_BASE64"] = base64.b64encode(pem).decode()
    settings["WEBHOOK_SECRET"] = getpass.getpass(
        "Webhook secret (leave blank for local use without webhooks) > "
    ).strip()
    if settings["WEBHOOK_SECRET"] and len(settings["WEBHOOK_SECRET"]) < 32:
        raise SystemExit("Use a webhook secret of at least 32 characters.")
    settings["POLL_OPEN_PRS"] = (
        "true"
        if input(
            "Automatically review open PRs on connected repositories every five minutes? [y/N] > "
        )
        .strip()
        .lower()
        in ("y", "yes")
        else "false"
    )
    update(settings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("step", choices=["init", "github", "openai"])
    step = parser.parse_args().step
    init()
    if step == "github":
        github()
    if step == "openai":
        update(
            {
                "OPENAI_API_KEY": required("OpenAI project API key", True),
                "OPENAI_MODEL": input("Model [gpt-6-luna] > ").strip() or "gpt-6-luna",
            }
        )
