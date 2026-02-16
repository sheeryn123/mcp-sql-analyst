"""Query tools: execute with safety, explain, validate."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from src.database.executor import QueryExecutionError, QueryExecutor
from src.safety.access_control import AccessController
from src.safety.sanitizer import SQLSanitizer

logger = logging.getLogger(__name__)


def register_query_tools(
    server: Server,
    executor: QueryExecutor,
    sanitizer: SQLSanitizer,
    access_controller: AccessController,
) -> None:
    """Register query-related MCP tools on the server."""

    @server.list_tools()
    async def list_query_tools() -> list[Tool]:
        return [
            Tool(
                name="query_database",
                description=(
                    "Execute a SQL query against the database with safety checks. "
                    "Returns columns, rows, execution time, and truncation status."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sql": {
                            "type": "string",
                            "description": "The SQL query to execute",
                        },
                        "params": {
                            "type": "object",
                            "description": "Optional named parameters for the query",
                            "default": {},
                        },
                    },
                    "required": ["sql"],
                },
            ),
            Tool(
                name="explain_query",
                description="Get the execution plan for a SQL query without running it.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sql": {
                            "type": "string",
                            "description": "The SQL query to explain",
                        },
                    },
                    "required": ["sql"],
                },
            ),
            Tool(
                name="validate_query",
                description=(
                    "Validate a SQL query without executing it. "
                    "Checks syntax, safety, and estimates cost."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sql": {
                            "type": "string",
                            "description": "The SQL query to validate",
                        },
                    },
                    "required": ["sql"],
                },
            ),
        ]

    @server.call_tool()
    async def call_query_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if name == "query_database":
            return _handle_query(arguments, executor, sanitizer, access_controller)
        elif name == "explain_query":
            return _handle_explain(arguments, executor, sanitizer)
        elif name == "validate_query":
            return _handle_validate(arguments, executor, sanitizer, access_controller)
        raise ValueError(f"Unknown tool: {name}")


def _handle_query(
    arguments: dict[str, Any],
    executor: QueryExecutor,
    sanitizer: SQLSanitizer,
    access_controller: AccessController,
) -> list[TextContent]:
    """Handle query_database tool call."""
    sql = arguments.get("sql", "")
    params = arguments.get("params", {})

    sanitization = sanitizer.check(sql)
    if not sanitization.is_safe:
        return [TextContent(
            type="text",
            text=json.dumps({
                "error": "Query failed safety check",
                "threats": sanitization.threats,
                "risk_level": sanitization.risk_level,
            }, indent=2),
        )]

    access_check = access_controller.check_query(sql)
    if not access_check.allowed:
        return [TextContent(
            type="text",
            text=json.dumps({
                "error": "Access denied",
                "violations": access_check.violations,
            }, indent=2),
        )]

    try:
        result = executor.execute(sql, params)
        return [TextContent(
            type="text",
            text=json.dumps({
                "columns": result.columns,
                "rows": result.rows,
                "row_count": result.row_count,
                "execution_time_ms": result.execution_time_ms,
                "truncated": result.truncated,
            }, indent=2, default=str),
        )]
    except QueryExecutionError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_explain(
    arguments: dict[str, Any],
    executor: QueryExecutor,
    sanitizer: SQLSanitizer,
) -> list[TextContent]:
    """Handle explain_query tool call."""
    sql = arguments.get("sql", "")

    sanitization = sanitizer.check(sql)
    if not sanitization.is_safe:
        return [TextContent(
            type="text",
            text=json.dumps({
                "error": "Query failed safety check",
                "threats": sanitization.threats,
            }, indent=2),
        )]

    try:
        explanation = executor.explain(sql)
        return [TextContent(
            type="text",
            text=json.dumps({
                "plan": explanation.plan,
                "plan_text": explanation.plan_text,
                "estimated_rows": explanation.estimated_rows,
                "estimated_cost": explanation.estimated_cost,
            }, indent=2, default=str),
        )]
    except QueryExecutionError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_validate(
    arguments: dict[str, Any],
    executor: QueryExecutor,
    sanitizer: SQLSanitizer,
    access_controller: AccessController,
) -> list[TextContent]:
    """Handle validate_query tool call."""
    sql = arguments.get("sql", "")

    sanitization = sanitizer.check(sql)
    validation = executor.validate(sql)
    access_check = access_controller.check_query(sql)

    all_errors = list(validation.errors)
    all_warnings = list(validation.warnings)

    if not sanitization.is_safe:
        all_errors.extend(sanitization.threats)
    if not access_check.allowed:
        all_errors.extend(access_check.violations)

    return [TextContent(
        type="text",
        text=json.dumps({
            "is_valid": validation.is_valid and sanitization.is_safe and access_check.allowed,
            "errors": all_errors,
            "warnings": all_warnings,
            "query_type": validation.query_type,
            "estimated_cost": validation.estimated_cost,
            "safety_risk_level": sanitization.risk_level,
        }, indent=2),
    )]
