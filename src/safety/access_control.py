"""Access control: table/column allowlist/blocklist, read-only enforcement."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

import sqlparse

from src.config import SafetySettings

logger = logging.getLogger(__name__)


@dataclass
class AccessCheckResult:
    """Result of an access control check."""

    allowed: bool
    violations: list[str] = field(default_factory=list)


class AccessController:
    """Enforces table/column-level access control."""

    def __init__(self, settings: SafetySettings) -> None:
        self._allowed_tables = set(settings.allowed_table_list)
        self._blocked_tables = set(settings.blocked_table_list)
        self._blocked_columns = set(c.lower() for c in settings.blocked_column_list)

    def check_query(self, sql: str) -> AccessCheckResult:
        """Check if a SQL query violates access control rules."""
        violations: list[str] = []

        tables = self._extract_tables(sql)
        columns = self._extract_columns(sql)

        for table in tables:
            table_clean = table.split(".")[-1].lower()
            if self._allowed_tables and table_clean not in {t.lower() for t in self._allowed_tables}:
                violations.append(f"Table '{table}' is not in the allowed tables list")
            if table_clean in {t.lower() for t in self._blocked_tables}:
                violations.append(f"Table '{table}' is blocked")

        for col in columns:
            col_clean = col.split(".")[-1].lower()
            if col_clean in self._blocked_columns:
                violations.append(f"Column '{col}' is blocked (sensitive data)")

        return AccessCheckResult(
            allowed=len(violations) == 0,
            violations=violations,
        )

    def check_table(self, table_name: str) -> AccessCheckResult:
        """Check if access to a specific table is allowed."""
        violations: list[str] = []
        table_lower = table_name.lower()

        if self._allowed_tables and table_lower not in {t.lower() for t in self._allowed_tables}:
            violations.append(f"Table '{table_name}' is not in the allowed tables list")

        if table_lower in {t.lower() for t in self._blocked_tables}:
            violations.append(f"Table '{table_name}' is blocked")

        return AccessCheckResult(allowed=len(violations) == 0, violations=violations)

    def check_columns(self, columns: list[str]) -> AccessCheckResult:
        """Check if access to specific columns is allowed."""
        violations: list[str] = []
        for col in columns:
            col_clean = col.split(".")[-1].lower()
            if col_clean in self._blocked_columns:
                violations.append(f"Column '{col}' is blocked (sensitive data)")
        return AccessCheckResult(allowed=len(violations) == 0, violations=violations)

    def filter_columns(self, columns: list[str]) -> list[str]:
        """Filter out blocked columns from a list."""
        return [
            col for col in columns
            if col.split(".")[-1].lower() not in self._blocked_columns
        ]

    def _extract_tables(self, sql: str) -> list[str]:
        """Extract table names from a SQL query."""
        tables: list[str] = []
        parsed = sqlparse.parse(sql.strip())
        if not parsed:
            return tables

        upper = sql.upper()

        from_pattern = re.findall(
            r'\bFROM\s+([a-zA-Z_][a-zA-Z0-9_.]*)', upper
        )
        join_pattern = re.findall(
            r'\bJOIN\s+([a-zA-Z_][a-zA-Z0-9_.]*)', upper
        )
        into_pattern = re.findall(
            r'\bINTO\s+([a-zA-Z_][a-zA-Z0-9_.]*)', upper
        )
        update_pattern = re.findall(
            r'\bUPDATE\s+([a-zA-Z_][a-zA-Z0-9_.]*)', upper
        )

        original_lower = sql.lower()
        all_matches = from_pattern + join_pattern + into_pattern + update_pattern

        for match in all_matches:
            start = original_lower.find(match.lower())
            if start >= 0:
                original = sql[start:start + len(match)]
                tables.append(original)
            else:
                tables.append(match)

        seen: set[str] = set()
        unique_tables: list[str] = []
        for t in tables:
            t_lower = t.lower()
            if t_lower not in seen:
                seen.add(t_lower)
                unique_tables.append(t)

        return unique_tables

    def _extract_columns(self, sql: str) -> list[str]:
        """Extract column references from a SQL query (best-effort)."""
        columns: list[str] = []

        select_match = re.search(
            r'\bSELECT\s+(.*?)\bFROM\b',
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if select_match:
            select_clause = select_match.group(1)
            if select_clause.strip() != "*":
                parts = select_clause.split(",")
                for part in parts:
                    part = part.strip()
                    alias_match = re.match(
                        r'([\w.]+)\s+(?:AS\s+)?[\w]+$', part, re.IGNORECASE
                    )
                    if alias_match:
                        columns.append(alias_match.group(1))
                    elif re.match(r'^[\w.]+$', part):
                        columns.append(part)

        where_match = re.search(
            r'\bWHERE\s+(.*?)(?:GROUP|ORDER|HAVING|LIMIT|$)',
            sql,
            re.IGNORECASE | re.DOTALL,
        )
        if where_match:
            where_clause = where_match.group(1)
            col_refs = re.findall(r'\b([a-zA-Z_]\w*(?:\.\w+)?)\s*(?:=|<|>|!=|LIKE|IN|IS)',
                                  where_clause, re.IGNORECASE)
            columns.extend(col_refs)

        return list(set(columns))
