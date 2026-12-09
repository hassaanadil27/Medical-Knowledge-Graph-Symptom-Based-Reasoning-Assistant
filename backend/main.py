"""FastAPI application entry point.

Run locally with:

    uvicorn backend.main:app --reload

The frontend is served from the same origin at http://127.0.0.1:8000/ and the
interactive API documentation is available at /docs.
"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from backend import config
from backend.api.routes import router
from backend.dependencies import build_services

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("medkg")


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        app.state.services = build_services()
        stats = app.state.services.kb.stats()
        logger.info(
            "Knowledge base loaded: %s diseases, %s symptoms, %s triples",
            stats["diseases"],
            stats["symptoms"],
            stats["triples"],
        )
    except Exception:
        # The API keeps running so that /api/health can report the failure clearly
        # instead of the process crashing with a stack trace in front of the user.
        logger.exception("Knowledge base could not be loaded")
        app.state.services = None
    yield


app = FastAPI(
    title=config.APP_TITLE,
    version=config.APP_VERSION,
    description=(
        "Educational decision-support prototype. It compares selected symptoms with a "
        "source-backed RDF knowledge graph using transparent rules. It does not diagnose "
        "and is not a medical device."
    ),
    lifespan=lifespan,
)

# The API is public, read-only and carries no credentials. CORS is enabled so the
# frontend also works when opened directly from the file system during a demo.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    messages = []
    for error in exc.errors():
        location = ".".join(
            str(part) for part in error["loc"] if part not in {"body", "query", "path"}
        )
        message = error["msg"].replace("Value error, ", "")
        messages.append(f"{location}: {message}" if location else message)
    return JSONResponse(
        status_code=422,
        content={"detail": "Invalid request. " + " ".join(messages)},
    )


@app.exception_handler(Exception)
async def unhandled_error_handler(request: Request, exc: Exception):
    # Log the full error for the developer, but never show a Python traceback to a user.
    logger.exception("Unhandled error while processing %s", request.url.path)
    return JSONResponse(
        status_code=500,
        content={
            "detail": (
                "An unexpected error occurred. Please try again, or restart the application if "
                "the problem continues."
            )
        },
    )


app.include_router(router)

# Serve the static frontend last so that /api routes take priority.
if config.FRONTEND_DIR.exists():
    app.mount("/", StaticFiles(directory=config.FRONTEND_DIR, html=True), name="frontend")
