"""Query suggestion tool: suggest queries based on schema context."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from src.database.introspector import SchemaIntrospector
from src.types import QuerySuggestion, TableInfo

logger = logging.getLogger(__name__)


def register_suggestion_tools(
    server: Server,
    introspector: SchemaIntrospector,
) -> None:
    """Register suggestion-related MCP tools."""

    @server.list_tools()
    async def list_suggestion_tools() -> list[Tool]:
        return [
            Tool(
                name="suggest_queries",
                description=(
                    "Suggest useful SQL queries based on the database schema. "
                    "Provides queries for exploration, aggregation, and analysis."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "table_name": {
                            "type": "string",
                            "description": "Focus suggestions on a specific table (optional)",
                            "default": "",
                        },
                        "category": {
                            "type": "string",
                            "enum": ["exploration", "aggregation", "joins", "analysis", "all"],
                            "description": "Category of suggestions",
                            "default": "all",
                        },
                    },
                },
            ),
        ]

    @server.call_tool()
    async def call_suggestion_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if name == "suggest_queries":
            return _handle_suggest(arguments, introspector)
        raise ValueError(f"Unknown tool: {name}")


def _handle_suggest(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    table_name = arguments.get("table_name", "")
    category = arguments.get("category", "all")

    try:
        if table_name:
            table_info = introspector.get_table_info(table_name)
            suggestions = _generate_table_suggestions(table_info, category)
        else:
            schema = introspector.get_full_schema()
            suggestions = _generate_schema_suggestions(schema.tables, category)

        return [TextContent(
            type="text",
            text=json.dumps(
                [s.model_dump() for s in suggestions],
                indent=2,
            ),
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _generate_table_suggestions(
    table: TableInfo,
    category: str,
) -> list[QuerySuggestion]:
    """Generate query suggestions for a specific table."""
    suggestions: list[QuerySuggestion] = []
    name = table.name
    columns = table.columns
    numeric_cols = [c for c in columns if _is_numeric_type(c.data_type)]
    text_cols = [c for c in columns if _is_text_type(c.data_type)]
    date_cols = [c for c in columns if _is_date_type(c.data_type)]

    if category in ("exploration", "all"):
        suggestions.append(QuerySuggestion(
            title=f"Preview {name}",
            description=f"View sample rows from {name}",
            sql=f"SELECT * FROM {name} LIMIT 10",
            category="exploration",
        ))
        suggestions.append(QuerySuggestion(
            title=f"Count rows in {name}",
            description=f"Total row count for {name}",
            sql=f"SELECT COUNT(*) AS total_rows FROM {name}",
            category="exploration",
        ))
        if columns:
            col_nulls = ", ".join(
                f"SUM(CASE WHEN {c.name} IS NULL THEN 1 ELSE 0 END) AS {c.name}_nulls"
                for c in columns[:5]
            )
            suggestions.append(QuerySuggestion(
                title=f"Null analysis for {name}",
                description=f"Count null values in each column of {name}",
                sql=f"SELECT {col_nulls} FROM {name}",
                category="exploration",
            ))

    if category in ("aggregation", "all") and numeric_cols:
        for col in numeric_cols[:3]:
            suggestions.append(QuerySuggestion(
                title=f"Statistics for {name}.{col.name}",
                description=f"Compute min, max, avg, and count for {col.name}",
                sql=(
                    f"SELECT MIN({col.name}) AS min_val, MAX({col.name}) AS max_val, "
                    f"AVG({col.name}) AS avg_val, COUNT({col.name}) AS count_val "
                    f"FROM {name}"
                ),
                category="aggregation",
            ))

        if text_cols and numeric_cols:
            grp = text_cols[0].name
            agg = numeric_cols[0].name
            suggestions.append(QuerySuggestion(
                title=f"{name}: {agg} by {grp}",
                description=f"Aggregate {agg} grouped by {grp}",
                sql=(
                    f"SELECT {grp}, COUNT(*) AS count, AVG({agg}) AS avg_{agg} "
                    f"FROM {name} GROUP BY {grp} ORDER BY count DESC LIMIT 20"
                ),
                category="aggregation",
            ))

    if category in ("joins", "all") and table.foreign_keys:
        for fk in table.foreign_keys[:3]:
            ref_table = fk.referred_table
            join_cond = " AND ".join(
                f"{name}.{sc} = {ref_table}.{rc}"
                for sc, rc in zip(fk.constrained_columns, fk.referred_columns)
            )
            suggestions.append(QuerySuggestion(
                title=f"Join {name} with {ref_table}",
                description=f"Join {name} to {ref_table} via foreign key",
                sql=(
                    f"SELECT {name}.*, {ref_table}.* "
                    f"FROM {name} "
                    f"JOIN {ref_table} ON {join_cond} "
                    f"LIMIT 20"
                ),
                category="joins",
            ))

    if category in ("analysis", "all"):
        if date_cols and numeric_cols:
            date_col = date_cols[0].name
            val_col = numeric_cols[0].name
            suggestions.append(QuerySuggestion(
                title=f"Time series: {val_col} over {date_col}",
                description=f"Analyze {val_col} trends over {date_col}",
                sql=(
                    f"SELECT DATE({date_col}) AS date, AVG({val_col}) AS avg_value, "
                    f"COUNT(*) AS count "
                    f"FROM {name} "
                    f"GROUP BY DATE({date_col}) ORDER BY date"
                ),
                category="analysis",
            ))

        if text_cols:
            col = text_cols[0].name
            suggestions.append(QuerySuggestion(
                title=f"Value distribution: {col}",
                description=f"Distribution of values in {col}",
                sql=(
                    f"SELECT {col}, COUNT(*) AS frequency, "
                    f"ROUND(COUNT(*) * 100.0 / (SELECT COUNT(*) FROM {name}), 2) AS percentage "
                    f"FROM {name} GROUP BY {col} ORDER BY frequency DESC LIMIT 20"
                ),
                category="analysis",
            ))

        if len(numeric_cols) >= 2:
            c1 = numeric_cols[0].name
            c2 = numeric_cols[1].name
            suggestions.append(QuerySuggestion(
                title=f"Outliers in {c1}",
                description=f"Find statistical outliers in {c1} using stddev",
                sql=(
                    f"SELECT * FROM {name} "
                    f"WHERE ABS({c1} - (SELECT AVG({c1}) FROM {name})) "
                    f"> 2 * (SELECT AVG(ABS({c1} - (SELECT AVG({c1}) FROM {name}))) FROM {name}) "
                    f"LIMIT 20"
                ),
                category="analysis",
            ))

    return suggestions


def _generate_schema_suggestions(
    tables: list[TableInfo],
    category: str,
) -> list[QuerySuggestion]:
    """Generate query suggestions across the entire schema."""
    suggestions: list[QuerySuggestion] = []

    suggestions.append(QuerySuggestion(
        title="Database overview",
        description="List all tables with row counts",
        sql="-- Run get_schema tool for complete database overview",
        category="exploration",
    ))

    for table in tables[:5]:
        table_suggestions = _generate_table_suggestions(table, category)
        suggestions.extend(table_suggestions[:3])

    fk_tables = [t for t in tables if t.foreign_keys]
    if len(fk_tables) >= 2 and category in ("joins", "all"):
        for table in fk_tables[:2]:
            for fk in table.foreign_keys[:1]:
                ref = fk.referred_table
                join_cond = " AND ".join(
                    f"{table.name}.{sc} = {ref}.{rc}"
                    for sc, rc in zip(fk.constrained_columns, fk.referred_columns)
                )
                suggestions.append(QuerySuggestion(
                    title=f"Cross-table: {table.name} + {ref}",
                    description=f"Join analysis of {table.name} and {ref}",
                    sql=(
                        f"SELECT COUNT(*) AS total, "
                        f"COUNT(DISTINCT {table.name}.rowid) AS unique_{table.name} "
                        f"FROM {table.name} "
                        f"JOIN {ref} ON {join_cond}"
                    ),
                    category="joins",
                ))

    return suggestions


def _is_numeric_type(data_type: str) -> bool:
    """Check if a data type is numeric."""
    numeric_keywords = {"int", "float", "double", "decimal", "numeric", "real", "money", "serial"}
    dt = data_type.lower()
    return any(kw in dt for kw in numeric_keywords)


def _is_text_type(data_type: str) -> bool:
    """Check if a data type is text/string."""
    text_keywords = {"char", "text", "string", "varchar", "clob", "name"}
    dt = data_type.lower()
    return any(kw in dt for kw in text_keywords)


def _is_date_type(data_type: str) -> bool:
    """Check if a data type is date/time."""
    date_keywords = {"date", "time", "timestamp", "datetime"}
    dt = data_type.lower()
    return any(kw in dt for kw in date_keywords)
