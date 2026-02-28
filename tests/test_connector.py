"""Tests for multi-database connection management."""

from __future__ import annotations

import pytest

from src.config import DatabaseSettings
from src.database.connector import ConnectionManager


class TestConnectionManager:
    """Tests for database connectivity."""

    def test_connection_test_succeeds(self, connection_manager: ConnectionManager) -> None:
        assert connection_manager.test_connection() is True

    def test_db_type_is_sqlite(self, connection_manager: ConnectionManager) -> None:
        assert connection_manager.db_type == "sqlite"

    def test_get_server_version(self, connection_manager: ConnectionManager) -> None:
        version = connection_manager.get_server_version()
        assert "SQLite" in version

    def test_engine_reuse(self, connection_manager: ConnectionManager) -> None:
        engine1 = connection_manager.engine
        engine2 = connection_manager.engine
        assert engine1 is engine2

    def test_invalid_scheme_rejected(self) -> None:
        with pytest.raises(ValueError, match="Unsupported"):
            DatabaseSettings(database_url="mongodb://localhost/test")

    def test_connect_context_manager(self, connection_manager: ConnectionManager) -> None:
        from sqlalchemy import text
        with connection_manager.connect() as conn:
            result = conn.execute(text("SELECT 1"))
            assert result.fetchone()[0] == 1
