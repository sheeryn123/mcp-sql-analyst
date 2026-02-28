"""Tests for query validation."""

from __future__ import annotations

from src.database.validator import QueryValidator


class TestQueryValidator:
    """Tests for syntax, safety, and complexity validation."""

    def test_valid_select(self, validator: QueryValidator) -> None:
        result = validator.validate("SELECT * FROM users WHERE id = 1")
        assert result.is_valid
        assert result.query_type == "SELECT"

    def test_empty_query(self, validator: QueryValidator) -> None:
        result = validator.validate("")
        assert not result.is_valid

    def test_write_rejected_read_only(self, validator: QueryValidator) -> None:
        result = validator.validate("INSERT INTO users (email) VALUES ('test@test.com')")
        assert not result.is_valid
        assert any("write" in e.lower() or "INSERT" in e for e in result.errors)

    def test_drop_rejected(self, validator: QueryValidator) -> None:
        result = validator.validate("DROP TABLE users")
        assert not result.is_valid

    def test_delete_rejected(self, validator: QueryValidator) -> None:
        result = validator.validate("DELETE FROM users")
        assert not result.is_valid

    def test_multiple_statements_rejected(self, validator: QueryValidator) -> None:
        result = validator.validate("SELECT 1; SELECT 2")
        assert not result.is_valid

    def test_dangerous_pattern_sleep(self, validator: QueryValidator) -> None:
        result = validator.validate("SELECT * FROM users WHERE SLEEP(5)")
        assert not result.is_valid

    def test_no_where_warning(self, validator: QueryValidator) -> None:
        result = validator.validate("SELECT * FROM users")
        assert any("WHERE" in w for w in result.warnings)

    def test_complexity_increases_with_joins(self, validator: QueryValidator) -> None:
        simple = validator.validate("SELECT * FROM users WHERE id = 1")
        complex_q = validator.validate(
            "SELECT u.*, o.*, oi.* FROM users u "
            "JOIN orders o ON u.id = o.user_id "
            "JOIN order_items oi ON o.id = oi.order_id "
            "GROUP BY u.id HAVING COUNT(*) > 1"
        )
        assert complex_q.estimated_cost > simple.estimated_cost

    def test_is_read_only_true(self, validator: QueryValidator) -> None:
        assert validator.is_read_only("SELECT * FROM users")

    def test_is_read_only_false(self, validator: QueryValidator) -> None:
        assert not validator.is_read_only("DELETE FROM users")
