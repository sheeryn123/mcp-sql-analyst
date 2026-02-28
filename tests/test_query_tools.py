"""Tests for query execution, explain, and validate tools."""

from __future__ import annotations

import pytest

from src.database.executor import QueryExecutionError, QueryExecutor


class TestQueryExecution:
    """Tests for the execute functionality."""

    def test_simple_select(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT COUNT(*) AS cnt FROM users")
        assert result.row_count == 1
        assert result.columns == ["cnt"]
        assert result.rows[0][0] == 5

    def test_select_with_where(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT first_name FROM users WHERE country = 'US'")
        assert result.row_count == 3
        assert "first_name" in result.columns

    def test_select_with_join(self, executor: QueryExecutor) -> None:
        result = executor.execute(
            "SELECT u.first_name, o.total_amount "
            "FROM users u JOIN orders o ON u.id = o.user_id "
            "WHERE o.status = 'delivered'"
        )
        assert result.row_count == 2
        assert len(result.columns) == 2

    def test_select_with_aggregation(self, executor: QueryExecutor) -> None:
        result = executor.execute(
            "SELECT category_id, AVG(price) AS avg_price "
            "FROM products GROUP BY category_id"
        )
        assert result.row_count > 0
        assert "avg_price" in result.columns

    def test_row_limit_truncation(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT * FROM order_items")
        assert result.row_count <= 100

    def test_execution_time_recorded(self, executor: QueryExecutor) -> None:
        result = executor.execute("SELECT 1")
        assert result.execution_time_ms > 0

    def test_write_query_rejected_in_read_only(self, executor: QueryExecutor) -> None:
        with pytest.raises(QueryExecutionError, match="validation failed"):
            executor.execute("INSERT INTO users (email, username, password_hash) VALUES ('x@x.com', 'x', 'h')")

    def test_drop_rejected(self, executor: QueryExecutor) -> None:
        with pytest.raises(QueryExecutionError, match="validation failed"):
            executor.execute("DROP TABLE users")


class TestQueryExplain:
    """Tests for the explain functionality."""

    def test_explain_simple_query(self, executor: QueryExecutor) -> None:
        explanation = executor.explain("SELECT * FROM users")
        assert explanation.plan_text

    def test_explain_join_query(self, executor: QueryExecutor) -> None:
        explanation = executor.explain(
            "SELECT u.first_name, p.name "
            "FROM users u "
            "JOIN orders o ON u.id = o.user_id "
            "JOIN order_items oi ON o.id = oi.order_id "
            "JOIN products p ON oi.product_id = p.id"
        )
        assert len(explanation.plan) > 0


class TestQueryValidate:
    """Tests for the validate functionality."""

    def test_valid_select(self, executor: QueryExecutor) -> None:
        result = executor.validate("SELECT * FROM users WHERE id = 1")
        assert result.is_valid
        assert result.query_type == "SELECT"

    def test_invalid_write_in_read_only(self, executor: QueryExecutor) -> None:
        result = executor.validate("DELETE FROM users WHERE id = 1")
        assert not result.is_valid
        assert any("write" in e.lower() or "DELETE" in e for e in result.errors)

    def test_empty_query(self, executor: QueryExecutor) -> None:
        result = executor.validate("")
        assert not result.is_valid

    def test_complexity_estimation(self, executor: QueryExecutor) -> None:
        result = executor.validate(
            "SELECT * FROM users u "
            "JOIN orders o ON u.id = o.user_id "
            "JOIN order_items oi ON o.id = oi.order_id "
            "GROUP BY u.id HAVING COUNT(*) > 1 ORDER BY u.id"
        )
        assert result.estimated_cost > 10
