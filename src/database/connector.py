"""Multi-database connection manager using SQLAlchemy."""

from __future__ import annotations

import logging
from contextlib import contextmanager
from typing import Any, Generator

from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.pool import QueuePool, StaticPool

from src.config import DatabaseSettings

logger = logging.getLogger(__name__)


class ConnectionManager:
    """Manages database connections for PostgreSQL, MySQL, SQLite, and DuckDB."""

    def __init__(self, settings: DatabaseSettings) -> None:
        self._settings = settings
        self._engine: Engine | None = None

    @property
    def engine(self) -> Engine:
        if self._engine is None:
            self._engine = self._create_engine()
        return self._engine

    @property
    def db_type(self) -> str:
        return self._settings.db_type

    @property
    def database_name(self) -> str:
        url = self._settings.database_url
        if self.db_type == "sqlite":
            parts = url.split("///")
            return parts[1] if len(parts) > 1 else "sqlite"
        if "/"  in url:
            return url.rsplit("/", 1)[-1].split("?")[0]
        return self.db_type

    def _create_engine(self) -> Engine:
        url = self._settings.database_url
        db_type = self.db_type
        kwargs: dict[str, Any] = {}

        if db_type == "sqlite":
            kwargs["poolclass"] = StaticPool
            kwargs["connect_args"] = {"check_same_thread": False}
        elif db_type == "duckdb":
            kwargs["poolclass"] = StaticPool
        else:
            kwargs["poolclass"] = QueuePool
            kwargs["pool_size"] = self._settings.pool_size
            kwargs["pool_recycle"] = self._settings.pool_recycle
            kwargs["pool_pre_ping"] = True

        engine = create_engine(url, **kwargs)

        if db_type == "sqlite":
            @event.listens_for(engine, "connect")
            def _set_sqlite_pragma(dbapi_conn: Any, _rec: Any) -> None:
                cursor = dbapi_conn.cursor()
                cursor.execute("PRAGMA journal_mode=WAL")
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        logger.info("Created %s engine for %s", db_type, self.database_name)
        return engine

    @contextmanager
    def connect(self) -> Generator[Connection, None, None]:
        """Get a database connection from the pool."""
        with self.engine.connect() as conn:
            yield conn

    def test_connection(self) -> bool:
        """Test database connectivity."""
        try:
            with self.connect() as conn:
                conn.execute(text("SELECT 1"))
            return True
        except Exception as exc:
            logger.error("Connection test failed: %s", exc)
            return False

    def dispose(self) -> None:
        """Dispose of the connection pool."""
        if self._engine is not None:
            self._engine.dispose()
            self._engine = None
            logger.info("Connection pool disposed")

    def get_server_version(self) -> str:
        """Get the database server version string."""
        try:
            with self.connect() as conn:
                if self.db_type == "sqlite":
                    row = conn.execute(text("SELECT sqlite_version()")).fetchone()
                    return f"SQLite {row[0]}" if row else "SQLite"
                elif self.db_type == "postgresql":
                    row = conn.execute(text("SELECT version()")).fetchone()
                    return str(row[0]) if row else "PostgreSQL"
                elif self.db_type == "mysql":
                    row = conn.execute(text("SELECT version()")).fetchone()
                    return f"MySQL {row[0]}" if row else "MySQL"
                elif self.db_type == "duckdb":
                    row = conn.execute(text("SELECT version()")).fetchone()
                    return f"DuckDB {row[0]}" if row else "DuckDB"
        except Exception as exc:
            logger.warning("Could not get server version: %s", exc)
        return self.db_type
