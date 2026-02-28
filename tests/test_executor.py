"""Tests for safe query execution."""

from __future__ import annotations

import pytest

from src.database.executor import QueryExecutionError, QueryExecutor


class TestQueryExecutor:
    """Tests for the query execution engine."""

    def test_execute_returns_result(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT 1 AS num")
        assert result.columns == ["num"]
        assert result.rows == [[1]]
        assert result.row_count == 1

    def test_execute_multiple_rows(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT id, name FROM products ORDER BY id")
        assert result.row_count == 7
        assert result.columns == ["id", "name"]

    def test_write_operation_blocked(self, executor: QueryExecutor) -> None:
        with pytest.raises(QueryExecutionError):
            executor.execute("UPDATE products SET price = 0 WHERE id = 1")

    def test_sample_data_returns_limited(self, executor: QueryExecutor) -> None:
        result = executor.get_sample_data("users", limit=2)
        assert result.row_count <= 2

    def test_execution_time_measured(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT * FROM categories")
        assert result.execution_time_ms >= 0

    def test_serialization_handles_none(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT NULL AS val")
        assert result.rows[0][0] is None

    def test_query_stored_in_result(self, executor: QueryExecutor) -> None:
        sql = "SELECT COUNT(*) FROM users"
        result = executor.execute(sql)
        assert result.query == sql
