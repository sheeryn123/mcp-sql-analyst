"""Tests for table/column allowlist/blocklist access control."""

from __future__ import annotations

from src.config import SafetySettings
from src.safety.access_control import AccessController


class TestAccessController:
    """Tests for access control enforcement."""

    def test_allowed_query(self, access_controller: AccessController) -> None:
        result = access_controller.check_query("SELECT * FROM users")
        assert result.allowed

    def test_blocked_table(self, access_controller: AccessController) -> None:
        result = access_controller.check_query("SELECT * FROM secrets")
        assert not result.allowed
        assert any("blocked" in v.lower() for v in result.violations)

    def test_blocked_column_in_select(self, access_controller: AccessController) -> None:
        result = access_controller.check_query("SELECT password_hash FROM users")
        assert not result.allowed

    def test_blocked_column_in_where(self, access_controller: AccessController) -> None:
        result = access_controller.check_query("SELECT email FROM users WHERE ssn = '123'")
        assert not result.allowed

    def test_check_table_allowed(self, access_controller: AccessController) -> None:
        result = access_controller.check_table("users")
        assert result.allowed

    def test_check_table_blocked(self, access_controller: AccessController) -> None:
        result = access_controller.check_table("secrets")
        assert not result.allowed

    def test_check_columns_safe(self, access_controller: AccessController) -> None:
        result = access_controller.check_columns(["email", "first_name"])
        assert result.allowed

    def test_check_columns_blocked(self, access_controller: AccessController) -> None:
        result = access_controller.check_columns(["email", "password_hash"])
        assert not result.allowed

    def test_filter_columns(self, access_controller: AccessController) -> None:
        columns = ["id", "email", "password_hash", "first_name", "ssn"]
        filtered = access_controller.filter_columns(columns)
        assert "password_hash" not in filtered
        assert "ssn" not in filtered
        assert "email" in filtered

    def test_allowlist_mode(self) -> None:
        settings = SafetySettings(
            allowed_tables="users,products",
            blocked_tables="",
            blocked_columns="",
        )
        ac = AccessController(settings)
        assert ac.check_table("users").allowed
        assert not ac.check_table("orders").allowed

    def test_empty_allowlist_allows_all(self) -> None:
        settings = SafetySettings(
            allowed_tables="",
            blocked_tables="",
            blocked_columns="",
        )
        ac = AccessController(settings)
        assert ac.check_table("anything").allowed
