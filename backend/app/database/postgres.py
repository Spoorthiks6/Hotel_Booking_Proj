from collections.abc import Generator
from typing import Any

import psycopg
from psycopg import Connection
from psycopg.rows import dict_row

from app.config import settings


def get_postgres_connection() -> Generator[Connection[dict[str, Any]], None, None]:
    connection = psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_database,
        user=settings.postgres_user,
        password=settings.postgres_password,
        connect_timeout=5,
        row_factory=dict_row,
    )
    try:
        yield connection
    finally:
        connection.close()
