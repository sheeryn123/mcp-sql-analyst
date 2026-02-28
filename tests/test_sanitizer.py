"""Tests for SQL injection prevention."""

from __future__ import annotations

import pytest

from src.safety.sanitizer import SQLSanitizer


class TestSQLSanitizer:
    """Tests for injection detection and sanitization."""

    def test_safe_select(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users WHERE id = 1")
        assert result.is_safe

    def test_or_injection_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users WHERE id = '' OR '1'='1'")
        assert not result.is_safe
        assert result.risk_level == "critical"

    def test_union_injection_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users UNION SELECT * FROM admin")
        assert not result.is_safe

    def test_comment_injection_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users WHERE name = 'admin'--")
        assert not result.is_safe

    def test_sleep_injection_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users WHERE SLEEP(10)")
        assert not result.is_safe

    def test_drop_table_injection(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT 1; DROP TABLE users")
        assert not result.is_safe

    def test_load_file_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT LOAD_FILE('/etc/passwd')")
        assert not result.is_safe

    def test_into_outfile_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT * FROM users INTO OUTFILE '/tmp/data'")
        assert not result.is_safe

    def test_exec_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("EXEC('DROP TABLE users')")
        assert not result.is_safe

    def test_xp_cmdshell_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("xp_cmdshell 'dir'")
        assert not result.is_safe

    def test_multiple_semicolons_detected(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("SELECT 1; SELECT 2; SELECT 3")
        assert not result.is_safe

    def test_write_keyword_in_read_only(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("DELETE FROM users WHERE id = 1")
        assert not result.is_safe

    def test_sanitize_identifier_valid(self, sanitizer: SQLSanitizer) -> None:
        assert sanitizer.sanitize_identifier("users") == "users"
        assert sanitizer.sanitize_identifier("my_table") == "my_table"
        assert sanitizer.sanitize_identifier("schema.table") == "schema.table"

    def test_sanitize_identifier_invalid(self, sanitizer: SQLSanitizer) -> None:
        with pytest.raises(ValueError):
            sanitizer.sanitize_identifier("'; DROP TABLE --")

    def test_sanitize_identifier_dangerous_keyword(self, sanitizer: SQLSanitizer) -> None:
        with pytest.raises(ValueError):
            sanitizer.sanitize_identifier("DROP")

    def test_sanitize_value(self, sanitizer: SQLSanitizer) -> None:
        assert sanitizer.sanitize_value("O'Brien") == "O''Brien"

    def test_allow_writes_mode(self) -> None:
        write_sanitizer = SQLSanitizer(allow_writes=True)
        result = write_sanitizer.check("INSERT INTO logs (msg) VALUES ('test')")
        assert result.is_safe

    def test_empty_query(self, sanitizer: SQLSanitizer) -> None:
        result = sanitizer.check("")
        assert not result.is_safe
