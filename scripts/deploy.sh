#!/bin/sh
# Run on the target Linux server, from a private checkout with .env configured.
set -eu
cd "$(dirname "$0")/.."
docker compose -f docker-compose.yml -f compose.https.yml config -q
docker compose up --build --wait --wait-timeout 180
docker compose exec -T app python - <<'PY'
import os
import urllib.request
import urllib.error
from urllib.parse import urlparse

origin = urlparse(os.environ['PUBLIC_URL'])
if origin.scheme != 'https' or not origin.hostname or origin.path or origin.username or origin.query or origin.fragment:
    raise SystemExit('Set PUBLIC_URL to an HTTPS origin without a trailing slash')
if len(os.environ['SESSION_SECRET'])<32:
    raise SystemExit('Session secret is too short')
try:
    urllib.request.urlopen('http://127.0.0.1:8000/api/reviews',timeout=5)
except urllib.error.HTTPError as exc:
    if exc.code!=401:raise
else:
    raise SystemExit('Anonymous requests can see reviews. Stopping deployment.')
PY
docker compose -f docker-compose.yml -f compose.https.yml up -d --wait --wait-timeout 180 proxy
