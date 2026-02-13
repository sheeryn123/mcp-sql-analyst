"""Query validation: syntax checking, safety analysis, complexity scoring."""

from __future__ import annotations

import logging
import re

import sqlparse
from sqlparse.sql import Parenthesis, Where
from sqlparse.tokens import Keyword, DML

from src.config import DatabaseSettings
from src.types import QueryValidation

logger = logging.getLogger(__name__)

# Statements considered write operations
WRITE_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "REPLACE",
    "MERGE",
    "GRANT",
    "REVOKE",
}

# Dangerous patterns that should never be allowed
DANGEROUS_PATTERNS = [
    r";\s*(DROP|DELETE|TRUNCATE|ALTER)\s",
    r"--\s*$",
    r"/\*.*?\*/",
    r"SLEEP\s*\(",
    r"BENCHMARK\s*\(",
    r"LOAD_FILE\s*\(",
    r"INTO\s+OUTFILE",
    r"INTO\s+DUMPFILE",
    r"EXEC\s*\(",
    r"xp_cmdshell",
]


class QueryValidator:
    """Validates SQL queries for syntax, safety, and complexity."""

    def __init__(self, settings: DatabaseSettings) -> None:
        self._settings = settings
        self._dangerous_re = [re.compile(p, re.IGNORECASE | re.DOTALL) for p in DANGEROUS_PATTERNS]

    def validate(self, sql: str) -> QueryValidation:
        """Full validation: syntax, safety, and complexity."""
        errors: list[str] = []
        warnings: list[str] = []

        sql_stripped = sql.strip().rstrip(";")
        if not sql_stripped:
            return QueryValidation(
                is_valid=False,
                errors=["Empty query"],
                query_type="",
            )

        parsed = sqlparse.parse(sql_stripped)
        if not parsed:
            return QueryValidation(
                is_valid=False,
                errors=["Could not parse SQL"],
                query_type="",
            )

        stmt = parsed[0]
        query_type = self._detect_query_type(stmt)

        if len(parsed) > 1:
            errors.append("Multiple statements are not allowed")

        if self._settings.read_only and query_type.upper() in WRITE_KEYWORDS:
            errors.append(
                f"Write operation '{query_type}' not allowed in read-only mode"
            )

        safety_errors, safety_warnings = self._check_safety(sql_stripped)
        errors.extend(safety_errors)
        warnings.extend(safety_warnings)

        complexity = self._estimate_complexity(sql_stripped, stmt)

        if complexity > self._settings.max_query_complexity:
            errors.append(
                f"Query complexity ({complexity:.0f}) exceeds maximum "
                f"({self._settings.max_query_complexity})"
            )

        if not self._has_where_clause(stmt) and query_type.upper() == "SELECT":
            warnings.append("Query has no WHERE clause — may return many rows")

        return QueryValidation(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            query_type=query_type,
            estimated_cost=complexity,
        )

    def _detect_query_type(self, stmt: sqlparse.sql.Statement) -> str:
        """Detect the type of SQL statement (SELECT, INSERT, etc.)."""
        for token in stmt.tokens:
            if token.ttype is DML:
                return token.normalized.upper()
            if token.ttype is Keyword:
                val = token.normalized.upper()
                if val in WRITE_KEYWORDS:
                    return val
        return "UNKNOWN"

    def _check_safety(self, sql: str) -> tuple[list[str], list[str]]:
        """Check for dangerous SQL patterns."""
        errors: list[str] = []
        warnings: list[str] = []

        for pattern in self._dangerous_re:
            if pattern.search(sql):
                errors.append(
                    f"Dangerous SQL pattern detected: {pattern.pattern}"
                )

        upper = sql.upper()
        if "UNION" in upper:
            warnings.append("UNION detected — verify this is intentional")
        if upper.count("SELECT") > 3:
            warnings.append("Multiple nested SELECTs detected — complex query")

        return errors, warnings

    def _has_where_clause(self, stmt: sqlparse.sql.Statement) -> bool:
        """Check if the statement contains a WHERE clause."""
        for token in stmt.tokens:
            if isinstance(token, Where):
                return True
        return False

    def _estimate_complexity(self, sql: str, stmt: sqlparse.sql.Statement) -> float:
        """Estimate query complexity as a numeric score."""
        score = 1.0
        upper = sql.upper()

        join_count = len(re.findall(r'\bJOIN\b', upper))
        score += join_count * 5

        subquery_count = upper.count("SELECT") - 1
        if subquery_count > 0:
            score += subquery_count * 8

        if "GROUP BY" in upper:
            score += 3
        if "ORDER BY" in upper:
            score += 2
        if "HAVING" in upper:
            score += 4
        if "DISTINCT" in upper:
            score += 3
        if "UNION" in upper:
            score += 6

        agg_funcs = ["COUNT(", "SUM(", "AVG(", "MIN(", "MAX("]
        for func in agg_funcs:
            score += upper.count(func) * 2

        if "LIKE" in upper:
            score += 2
        if "IN (" in upper:
            score += 2
        if "EXISTS" in upper:
            score += 5
        if "CASE " in upper:
            score += 3

        window_funcs = ["ROW_NUMBER(", "RANK(", "DENSE_RANK(", "OVER(", "PARTITION BY"]
        for wf in window_funcs:
            if wf in upper:
                score += 4

        if not self._has_where_clause(stmt):
            score += 5

        return score

    def is_read_only(self, sql: str) -> bool:
        """Check if a query is read-only."""
        sql_stripped = sql.strip().rstrip(";")
        parsed = sqlparse.parse(sql_stripped)
        if not parsed:
            return False
        query_type = self._detect_query_type(parsed[0])
        return query_type.upper() not in WRITE_KEYWORDS
