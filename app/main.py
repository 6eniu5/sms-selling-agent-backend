from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlmodel import Session
from starlette.exceptions import HTTPException as StarletteHTTPException

from .agent_brain import get_brain
from .config import get_settings
from .db import engine, init_db
from .logging_config import configure_logging
from .messaging import SmsJob, SmsWorker, sms_queue
from .processing import process_inbound
from .routers import convos, health, listings, sms
from .seed import seed_demo_listing

settings = get_settings()
configure_logging()


def _make_worker() -> SmsWorker:
    """Wire the queue to the processing pipeline. The worker opens its own session
    per job; the brain is resolved once here."""
    brain = get_brain()

    def handler(session: Session, job: SmsJob) -> None:
        process_inbound(session, brain, job)

    return SmsWorker(sms_queue, lambda: Session(engine), handler)


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker: SmsWorker | None = None
    if settings.auto_create_tables:
        init_db()
        # Dev convenience: make the demo auction available from a cold start.
        with Session(engine) as session:
            seed_demo_listing(session)
        # Start the background SMS worker (in prod this would be its own process).
        worker = _make_worker()
        worker.start()
    yield
    if worker is not None:
        worker.stop()


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, version="0.1.0", lifespan=lifespan)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Consistent error envelope: every error returns {"error": {code, message, details?}}.
    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError):
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content=jsonable_encoder(
                {
                    "error": {
                        "code": "validation_error",
                        "message": "Request validation failed.",
                        "details": exc.errors(),
                    }
                }
            ),
        )

    @app.exception_handler(StarletteHTTPException)
    async def on_http_error(request: Request, exc: StarletteHTTPException):
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": "http_error", "message": exc.detail}},
        )

    app.include_router(health.router)
    app.include_router(sms.router)
    app.include_router(listings.router)
    app.include_router(convos.router)
    return app


app = create_app()
