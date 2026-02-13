"""Safe query execution with timeouts, row limits, and result formatting."""

from __future__ import annotations

import logging
import time
from typing import Any

from sqlalchemy import text
from sqlalchemy.engine import CursorResult

from src.config import DatabaseSettings
from src.database.connector import ConnectionManager
from src.database.validator import QueryValidator
from src.types import QueryExplanation, QueryResult, QueryValidation

logger = logging.getLogger(__name__)


class QueryExecutor:
    """Executes SQL queries with safety guardrails."""

    def __init__(
        self,
        connection_manager: ConnectionManager,
        validator: QueryValidator,
        settings: DatabaseSettings,
    ) -> None:
        self._cm = connection_manager
        self._validator = validator
        self._settings = settings

    def execute(self, sql: str, params: dict[str, Any] | None = None) -> QueryResult:
        """Execute a SQL query with validation, timeout, and row limits."""
        validation = self._validator.validate(sql)
        if not validation.is_valid:
            raise QueryExecutionError(
                f"Query validation failed: {'; '.join(validation.errors)}"
            )

        sql_stripped = sql.strip().rstrip(";")
        max_rows = self._settings.max_rows

        start = time.perf_counter()
        try:
            with self._cm.connect() as conn:
                if self._cm.db_type == "postgresql":
                    conn.execute(
                        text(f"SET statement_timeout = {self._settings.query_timeout_seconds * 1000}")
                    )
                elif self._cm.db_type == "mysql":
                    conn.execute(
                        text(f"SET max_execution_time = {self._settings.query_timeout_seconds * 1000}")
                    )

                result: CursorResult = conn.execute(text(sql_stripped), params or {})

                if result.returns_rows:
                    columns = list(result.keys())
                    rows_raw = result.fetchmany(max_rows + 1)
                    truncated = len(rows_raw) > max_rows
                    rows_raw = rows_raw[:max_rows]
                    rows = [self._serialize_row(row) for row in rows_raw]
                else:
                    columns = []
                    rows = []
                    truncated = False

        except Exception as exc:
            elapsed = (time.perf_counter() - start) * 1000
            logger.error("Query execution failed after %.1fms: %s", elapsed, exc)
            raise QueryExecutionError(f"Execution failed: {exc}") from exc

        elapsed = (time.perf_counter() - start) * 1000

        return QueryResult(
            columns=columns,
            rows=rows,
            row_count=len(rows),
            execution_time_ms=round(elapsed, 2),
            truncated=truncated,
            query=sql_stripped,
        )

    def validate(self, sql: str) -> QueryValidation:
        """Validate a query without executing it."""
        return self._validator.validate(sql)

    def explain(self, sql: str) -> QueryExplanation:
        """Get the execution plan for a query."""
        sql_stripped = sql.strip().rstrip(";")

        db_type = self._cm.db_type
        if db_type == "postgresql":
            explain_sql = f"EXPLAIN (FORMAT JSON) {sql_stripped}"
        elif db_type == "mysql":
            explain_sql = f"EXPLAIN FORMAT=JSON {sql_stripped}"
        elif db_type == "sqlite":
            explain_sql = f"EXPLAIN QUERY PLAN {sql_stripped}"
        else:
            explain_sql = f"EXPLAIN {sql_stripped}"

        try:
            with self._cm.connect() as conn:
                result = conn.execute(text(explain_sql))
                rows = result.fetchall()

                if db_type in ("postgresql", "mysql"):
                    plan_data = []
                    plan_text_lines = []
                    for row in rows:
                        row_dict = dict(row._mapping) if hasattr(row, "_mapping") else {"plan": str(row)}
                        plan_data.append(row_dict)
                        plan_text_lines.append(str(row_dict))
                    return QueryExplanation(
                        plan=plan_data,
                        plan_text="\n".join(plan_text_lines),
                    )
                else:
                    plan_data = []
                    plan_text_lines = []
                    for row in rows:
                        row_tuple = tuple(row)
                        entry = {
                            "id": row_tuple[0] if len(row_tuple) > 0 else None,
                            "parent": row_tuple[1] if len(row_tuple) > 1 else None,
                            "notused": row_tuple[2] if len(row_tuple) > 2 else None,
                            "detail": row_tuple[3] if len(row_tuple) > 3 else None,
                        }
                        plan_data.append(entry)
                        plan_text_lines.append(
                            str(entry.get("detail", str(row_tuple)))
                        )
                    return QueryExplanation(
                        plan=plan_data,
                        plan_text="\n".join(plan_text_lines),
                    )

        except Exception as exc:
            logger.error("EXPLAIN failed: %s", exc)
            raise QueryExecutionError(f"EXPLAIN failed: {exc}") from exc

    def get_sample_data(
        self, table_name: str, limit: int = 10, schema: str | None = None
    ) -> QueryResult:
        """Get sample rows from a table."""
        qualified = f"{schema}.{table_name}" if schema else table_name
        sql = f"SELECT * FROM {qualified} LIMIT {min(limit, self._settings.max_rows)}"  # noqa: S608
        return self.execute(sql)

    def _serialize_row(self, row: Any) -> list[Any]:
        """Convert a database row to a JSON-serializable list."""
        result = []
        for val in row:
            if val is None:
                result.append(None)
            elif isinstance(val, (int, float, str, bool)):
                result.append(val)
            elif isinstance(val, bytes):
                result.append(val.hex())
            else:
                result.append(str(val))
        return result


class QueryExecutionError(Exception):
    """Raised when query execution fails."""
