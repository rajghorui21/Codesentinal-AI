import base64
import time
import httpx, jwt
from fastapi import HTTPException
from .auth import setting


_grant = None


async def installation_token(client):
    global _grant
    app_id = setting("GITHUB_APP_ID")
    install = setting("GITHUB_INSTALLATION_ID")
    now = int(time.time())
    if _grant and _grant[:2] == (app_id, install) and _grant[2] > now:
        return _grant[3]
    if not install.isdecimal() or not app_id.isdecimal():
        raise HTTPException(503, "Set numeric GitHub App and installation IDs.")
    try:
        encoded = setting("GITHUB_PRIVATE_KEY_BASE64")
        key = (
            base64.b64decode(encoded, validate=True)
            if encoded
            else setting("GITHUB_PRIVATE_KEY").replace("\\n", "\n")
        )
        signed = jwt.encode(
            dict(iat=now - 60, exp=now + 480, iss=app_id), key, algorithm="RS256"
        )
    except (TypeError, ValueError, jwt.PyJWTError):
        raise HTTPException(503, "Check the GitHub App private key.") from None
    grant = await client.post(
        f"/app/installations/{install}/access_tokens",
        headers={"Authorization": "Bearer " + signed},
    )
    if grant.status_code != 201:
        raise HTTPException(
            502,
            "GitHub installation authorization failed. Check the App ID, installation ID and private key.",
        )
    token = grant.json()["token"]
    _grant = (app_id, install, now + 3000, token)
    return token


async def github(path, method="GET", **kwargs):
    async with httpx.AsyncClient(
        base_url="https://api.github.com", timeout=30
    ) as client:
        token = setting("GITHUB_TOKEN")
        if setting("GITHUB_APP_ID"):
            token = await installation_token(client)
        if token:
            client.headers["Authorization"] = "Bearer " + token
        response = await client.request(method, path, **kwargs)
        if not response.is_success:
            raise HTTPException(
                502,
                f"GitHub returned {response.status_code}. Check access and rate limits.",
            )
        return response.json()


async def pages(path, key=None):
    for page in range(1, 31):
        result = await github(path, params={"per_page": 100, "page": page})
        rows = result[key] if key else result
        for item in rows:
            yield item
        if len(rows) < 100:
            return
