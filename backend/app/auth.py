import os, time, secrets, hmac
from urllib.parse import urlencode
import httpx, jwt
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import RedirectResponse, JSONResponse

router = APIRouter()


def setting(name):
    return os.getenv(name, "").strip()


def origin():
    return setting("PUBLIC_URL").rstrip("/")


def enabled():
    return any(
        setting(k)
        for k in [
            "PUBLIC_URL",
            "GITHUB_CLIENT_ID",
            "GITHUB_OWNER_ID",
            "GITHUB_APP_ID",
            "WEBHOOK_SECRET",
        ]
    )


def secret():
    key = setting("SESSION_SECRET")
    if (
        len(key) < 32
        or not origin()
        or not all(
            setting(k)
            for k in ("GITHUB_CLIENT_ID", "GITHUB_CLIENT_SECRET", "GITHUB_OWNER_ID")
        )
    ):
        raise HTTPException(
            503, "Configure GitHub sign-in, owner ID, public URL and session secret."
        )
    return key


def owners():
    return {
        value.strip()
        for value in setting("GITHUB_OWNER_ID").split(",")
        if value.strip().isdecimal()
    }


def authorized(request):
    if not enabled():
        return True
    try:
        return (
            jwt.decode(
                request.cookies.get("session", ""),
                secret(),
                algorithms=["HS256"],
                audience="dashboard",
                options={"require": ["exp", "sub"]},
            )["sub"]
            in owners()
        )
    except (jwt.InvalidTokenError, HTTPException):
        return False


async def protect(request, call_next):
    path = request.url.path
    if path.startswith("/api/") and path not in (
        "/api/health",
        "/api/ready",
        "/api/webhooks/github",
    ):
        if not authorized(request):
            return JSONResponse({"detail": "Sign in with GitHub."}, 401)
        if request.method != "GET":
            allowed = (
                [origin()]
                if enabled()
                else [
                    "http://" + h + ":" + p
                    for h in ["localhost", "127.0.0.1"]
                    for p in ["8000", "5173", str(request.url.port)]
                ]
            )
            if (
                request.headers.get("origin")
                and request.headers["origin"] not in allowed
            ):
                return JSONResponse({"detail": "Origin rejected"}, 403)
            if (
                request.headers.get("content-type", "").split(";")[0]
                != "application/json"
            ):
                return JSONResponse({"detail": "Expected JSON"}, 415)
    return await call_next(request)


def cookie(response, name, value, seconds):
    response.set_cookie(
        name,
        value,
        max_age=seconds,
        httponly=True,
        secure=origin().startswith("https://"),
        samesite="lax",
    )


@router.get("/auth/github")
def login():
    secret()
    state = secrets.token_urlsafe(32)
    query = urlencode(
        dict(
            client_id=setting("GITHUB_CLIENT_ID"),
            state=state,
            redirect_uri=origin() + "/auth/callback",
        )
    )
    response = RedirectResponse("https://github.com/login/oauth/authorize?" + query)
    cookie(response, "oauth_state", state, 600)
    return response


@router.get("/auth/callback")
async def callback(request: Request, code: str, state: str):
    key = secret()
    if not state or not hmac.compare_digest(
        state.encode(), request.cookies.get("oauth_state", "").encode()
    ):
        raise HTTPException(400, "Invalid OAuth state")
    async with httpx.AsyncClient() as client:
        token = await client.post(
            "https://github.com/login/oauth/access_token",
            headers={"Accept": "application/json"},
            data=dict(
                client_id=setting("GITHUB_CLIENT_ID"),
                client_secret=setting("GITHUB_CLIENT_SECRET"),
                code=code,
                redirect_uri=origin() + "/auth/callback",
            ),
        )
        if not token.is_success or not token.json().get("access_token"):
            raise HTTPException(403, "Authorization failed")
        user = await client.get(
            "https://api.github.com/user",
            headers={"Authorization": "Bearer " + token.json()["access_token"]},
        )
        if not user.is_success or str(user.json().get("id")) not in owners():
            raise HTTPException(403, "This workspace is restricted to its owner")
    response = RedirectResponse(origin() + "/")
    response.delete_cookie("oauth_state")
    cookie(
        response,
        "session",
        jwt.encode(
            dict(
                sub=str(user.json()["id"]),
                aud="dashboard",
                exp=int(time.time()) + 28800,
            ),
            key,
            algorithm="HS256",
        ),
        28800,
    )
    return response


@router.post("/api/logout")
def logout():
    response = JSONResponse({"ok": True})
    response.delete_cookie("session")
    return response
