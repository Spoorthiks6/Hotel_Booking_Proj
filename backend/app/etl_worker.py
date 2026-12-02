import argparse
import logging
import time
from typing import Any

import psycopg
from psycopg import Connection, Error as PsycopgError
from pymongo import MongoClient
from pymongo.errors import PyMongoError

from app.config import settings
from app.services.analytics_etl import initialize_analytics_schema, sync_analytics

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def _connect_postgres() -> Connection[Any]:
    return psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_database,
        user=settings.postgres_user,
        password=settings.postgres_password,
        connect_timeout=5,
    )


def run_worker(run_once: bool = False) -> None:
    if settings.analytics_sync_interval_seconds < 1:
        raise ValueError("ANALYTICS_SYNC_INTERVAL_SECONDS must be at least 1")

    with _connect_postgres() as connection:
        initialize_analytics_schema(connection)

    with MongoClient(settings.mongodb_uri, serverSelectionTimeoutMS=5000) as client:
        mongo = client[settings.mongodb_database]
        while True:
            try:
                with _connect_postgres() as connection:
                    result = sync_analytics(mongo, connection)
                if not result["skipped"] and (result["bookings"] or result["rooms"]):
                    logger.info(
                        "Incremental analytics sync complete: %s bookings, %s rooms",
                        result["bookings"],
                        result["rooms"],
                    )
                elif not result["skipped"]:
                    logger.debug("Incremental analytics sync found no changes")
            except (PyMongoError, PsycopgError, ValueError):
                logger.exception("Incremental analytics sync failed")
                if run_once:
                    raise
            if run_once:
                return
            time.sleep(settings.analytics_sync_interval_seconds)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Incrementally sync MongoDB analytics to PostgreSQL"
    )
    parser.add_argument("--once", action="store_true", help="Run one sync pass and exit")
    args = parser.parse_args()
    run_worker(run_once=args.once)


if __name__ == "__main__":
    main()
