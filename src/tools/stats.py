"""Stats tools: get_table_stats, get_sample_data."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from src.analytics.statistics import StatisticsEngine
from src.database.executor import QueryExecutionError, QueryExecutor
from src.database.introspector import SchemaIntrospector

logger = logging.getLogger(__name__)


def register_stats_tools(
    server: Server,
    executor: QueryExecutor,
    introspector: SchemaIntrospector,
    stats_engine: StatisticsEngine,
) -> None:
    """Register statistics-related MCP tools."""

    @server.list_tools()
    async def list_stats_tools() -> list[Tool]:
        return [
            Tool(
                name="get_table_stats",
                description=(
                    "Get statistical summary for a table or query result. "
                    "Includes count, nulls, unique values, mean, median, std dev, quartiles."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "table_name": {
                            "type": "string",
                            "description": "Name of the table to analyze",
                        },
                        "columns": {
                            "type": "array",
                            "items": {"type": "string"},
                            "description": "Specific columns to analyze (empty = all)",
                            "default": [],
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Max rows to analyze",
                            "default": 1000,
                        },
                    },
                    "required": ["table_name"],
                },
            ),
            Tool(
                name="get_sample_data",
                description="Get a sample of rows from a table.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "table_name": {
                            "type": "string",
                            "description": "Name of the table",
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Number of rows to return",
                            "default": 10,
                        },
                    },
                    "required": ["table_name"],
                },
            ),
        ]

    @server.call_tool()
    async def call_stats_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if name == "get_table_stats":
            return _handle_table_stats(arguments, executor, stats_engine)
        elif name == "get_sample_data":
            return _handle_sample_data(arguments, executor)
        raise ValueError(f"Unknown tool: {name}")


def _handle_table_stats(
    arguments: dict[str, Any],
    executor: QueryExecutor,
    stats_engine: StatisticsEngine,
) -> list[TextContent]:
    table_name = arguments.get("table_name", "")
    requested_cols = arguments.get("columns", [])
    limit = arguments.get("limit", 1000)

    try:
        if requested_cols:
            col_str = ", ".join(requested_cols)
            sql = f"SELECT {col_str} FROM {table_name} LIMIT {limit}"  # noqa: S608
        else:
            sql = f"SELECT * FROM {table_name} LIMIT {limit}"  # noqa: S608

        result = executor.execute(sql)
        table_stats = stats_engine.compute_table_stats(
            table_name, result.columns, result.rows
        )

        return [TextContent(
            type="text",
            text=json.dumps(table_stats.model_dump(), indent=2, default=str),
        )]
    except QueryExecutionError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_sample_data(
    arguments: dict[str, Any],
    executor: QueryExecutor,
) -> list[TextContent]:
    table_name = arguments.get("table_name", "")
    limit = arguments.get("limit", 10)

    try:
        result = executor.get_sample_data(table_name, limit)
        return [TextContent(
            type="text",
            text=json.dumps({
                "table": table_name,
                "columns": result.columns,
                "rows": result.rows,
                "row_count": result.row_count,
            }, indent=2, default=str),
        )]
    except QueryExecutionError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]
