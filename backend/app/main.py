import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncGenerator

import psycopg
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo import MongoClient
from pymongo.errors import PyMongoError
from psycopg import Error as PsycopgError
from starlette.middleware.sessions import SessionMiddleware
from starlette.requests import Request

from app.config import settings
from app.database.mongo import create_indexes
from app.routers import (
    analytics,
    ai,
    access,
    auth,
    bookings,
    hotels,
    ml,
    media,
    price_overrides,
    reviews,
    rooms,
    users,
)
from app.services.analytics_etl import initialize_analytics_schema
from app.utils.errors import register_error_handlers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def create_app(database=None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(application: FastAPI) -> AsyncGenerator[None, None]:
        if not settings.jwt_secret:
            raise RuntimeError("JWT_SECRET must be configured before starting the API")
        if database is not None:
            application.state.database = database
            create_indexes(database)
            yield
            return
        client = MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000)
        database_handle = client[settings.mongodb_database]
        try:
            client.admin.command("ping")
            create_indexes(database_handle)
            with psycopg.connect(
                host=settings.postgres_host,
                port=settings.postgres_port,
                dbname=settings.postgres_database,
                user=settings.postgres_user,
                password=settings.postgres_password,
                connect_timeout=5,
            ) as postgres_connection:
                initialize_analytics_schema(postgres_connection)
            application.state.mongo_client = client
            application.state.database = database_handle
            yield
        finally:
            client.close()

    application = FastAPI(title="Hotel Booking API", version="0.1.0", lifespan=lifespan)
    application.add_middleware(
        SessionMiddleware,
        secret_key=settings.oauth_session_secret or settings.jwt_secret,
        session_cookie="hotel_booking_oauth",
        max_age=600,
        same_site="lax",
        https_only=settings.app_env.lower() in {"prod", "production"},
        path="/api/auth/google",
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    register_error_handlers(application)
    for api_router in (
        auth.router,
        access.router,
        users.router,
        hotels.router,
        rooms.router,
        bookings.router,
        reviews.router,
        price_overrides.router,
        analytics.router,
        ml.router,
        ai.router,
        media.router,
    ):
        application.include_router(api_router)

    @application.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/health/ready", tags=["health"])
    def readiness(request: Request) -> JSONResponse:
        services = {"mongodb": "ok", "postgres": "ok"}
        mongo_client = getattr(request.app.state, "mongo_client", None)
        if mongo_client is not None:
            try:
                mongo_client.admin.command("ping")
            except PyMongoError:
                logger.exception("MongoDB readiness check failed")
                services["mongodb"] = "unavailable"
        else:
            services["mongodb"] = "ok"

        try:
            with psycopg.connect(
                host=settings.postgres_host,
                port=settings.postgres_port,
                dbname=settings.postgres_database,
                user=settings.postgres_user,
                password=settings.postgres_password,
                connect_timeout=2,
            ) as connection:
                connection.execute("SELECT 1")
        except PsycopgError:
            logger.exception("PostgreSQL readiness check failed")
            services["postgres"] = "unavailable"

        ready = all(state == "ok" for state in services.values())
        return JSONResponse(
            status_code=200 if ready else 503,
            content={"status": "ready" if ready else "not_ready", "services": services},
        )

    return application


app = create_app()
