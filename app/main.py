"""GENESIS: ask one question about a genome, without seeing the genome."""

import logging
import os
import threading
from contextlib import asynccontextmanager
from pathlib import Path

import psycopg
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.api import admin, auth, consents, identity, projects, questions
from app.core.config import ALLOWED_HOSTS, PURPOSES
from app.db.database import get_connection
from app.services.question_service import Refused

STATIC = Path(__file__).parent / "static"
log = logging.getLogger("genesis")

LOADING = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>GENESIS</title><link rel="stylesheet" href="/static/style.css"></head>
<body><main class="page" style="padding:3rem 1.5rem;max-width:40rem;margin:auto">
<h1>GENESIS is getting the demo ready</h1>
<p>First boot downloads public chromosome-22 data and encrypts it. That takes a few minutes. This page refreshes by itself.</p>
</main><script>setTimeout(() => location.reload(), 8000)</script></body></html>"""


class _Boot:
    ready = True
    error = None


boot = _Boot()


def _prepare():
    try:
        from app.setup import ensure_ready
        ensure_ready()
        boot.ready = True
        log.info("GENESIS demo is ready.")
    except Exception:
        log.exception("GENESIS setup failed")
        boot.error = "setup failed"


@asynccontextmanager
async def lifespan(_: FastAPI):
    if os.getenv("GENESIS_AUTO_SETUP") == "1":
        boot.ready = False
        threading.Thread(target=_prepare, daemon=True, name="genesis-setup").start()
    yield


app = FastAPI(title="GENESIS", version="1.0.0",
              description="Ask one question about a genome, without seeing the genome.",
              lifespan=lifespan)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)
if os.getenv("RENDER") or os.getenv("VERCEL"):
    from uvicorn.middleware.proxy_headers import ProxyHeadersMiddleware
    app.add_middleware(ProxyHeadersMiddleware, trusted_hosts="*")

# /docs loads its own scripts from elsewhere, so it needs looser rules than the app.
PAGE_RULES = ("default-src 'self'; img-src 'self' data:; object-src 'none'; base-uri 'none'; "
              "form-action 'self'; frame-ancestors 'none'")


@app.middleware("http")
async def safe_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    if request.url.path not in ("/docs", "/redoc"):
        response.headers["Content-Security-Policy"] = PAGE_RULES
    # Pages may be kept if rechecked each time. Answers must never be kept at all.
    is_page = request.url.path == "/" or request.url.path.startswith("/static")
    response.headers["Cache-Control"] = "no-cache" if is_page else "no-store"
    return response


@app.exception_handler(Refused)
def refused(request: Request, exc: Refused):
    return JSONResponse({"detail": exc.message, "stopped_at": exc.stopped_at}, status_code=exc.status)


@app.exception_handler(RequestValidationError)
def not_filled_in_right(request: Request, exc: RequestValidationError):
    """One plain sentence. The default reply repeats what was typed, passwords included."""
    problem = exc.errors()[0]
    field = str(problem["loc"][-1]).replace("_", " ")
    message = problem["msg"].removeprefix("Value error, ") if problem["type"] == "value_error" else f"Please check “{field}”: {problem['msg'].lower()}."
    return JSONResponse({"detail": message}, status_code=422)


@app.exception_handler(psycopg.Error)
def database_trouble(request: Request, exc: psycopg.Error):
    log.error("Database error on %s: %s", request.url.path, exc)
    return JSONResponse({"detail": "The database isn't available right now. Please try again in a moment."}, status_code=503)


@app.get("/health", tags=["status"])
def health():
    if boot.error:
        return JSONResponse({"status": "error"}, status_code=503)
    if not boot.ready:
        return {"status": "starting"}
    with get_connection() as conn:
        conn.execute("SELECT 1")
    return {"status": "healthy"}


@app.get("/purposes", tags=["status"])
def purposes():
    return PURPOSES


for part in (auth, consents, projects, questions, admin, identity):
    app.include_router(part.router)


@app.get("/", include_in_schema=False)
def page():
    if boot.error:
        return HTMLResponse("<p>GENESIS could not finish setup. Check the host logs.</p>", status_code=503)
    if not boot.ready:
        return HTMLResponse(LOADING)
    return FileResponse(STATIC / "index.html")


app.mount("/static", StaticFiles(directory=STATIC), name="static")
