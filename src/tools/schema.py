"""Schema tools: get_schema, get_table_info, search_schema, get_relationships, get_erd."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from src.database.introspector import SchemaIntrospector

logger = logging.getLogger(__name__)


def register_schema_tools(
    server: Server,
    introspector: SchemaIntrospector,
) -> None:
    """Register schema-related MCP tools."""

    @server.list_tools()
    async def list_schema_tools() -> list[Tool]:
        return [
            Tool(
                name="get_schema",
                description=(
                    "Get the complete database schema including all tables, columns, "
                    "types, constraints, and indexes."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "schema_name": {
                            "type": "string",
                            "description": "Optional schema/namespace to inspect",
                            "default": None,
                        },
                    },
                },
            ),
            Tool(
                name="get_table_info",
                description="Get detailed metadata for a specific table.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "table_name": {
                            "type": "string",
                            "description": "Name of the table",
                        },
                        "schema_name": {
                            "type": "string",
                            "description": "Optional schema name",
                            "default": None,
                        },
                    },
                    "required": ["table_name"],
                },
            ),
            Tool(
                name="search_schema",
                description="Search tables and columns by name.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Search term to match against table/column names",
                        },
                        "search_type": {
                            "type": "string",
                            "enum": ["tables", "columns", "both"],
                            "description": "What to search",
                            "default": "both",
                        },
                    },
                    "required": ["query"],
                },
            ),
            Tool(
                name="get_relationships",
                description="Get all foreign key relationships in the database.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "schema_name": {
                            "type": "string",
                            "description": "Optional schema name",
                            "default": None,
                        },
                    },
                },
            ),
            Tool(
                name="get_erd",
                description="Generate an Entity-Relationship Diagram in Mermaid syntax.",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "schema_name": {
                            "type": "string",
                            "description": "Optional schema name",
                            "default": None,
                        },
                    },
                },
            ),
        ]

    @server.call_tool()
    async def call_schema_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if name == "get_schema":
            return _handle_get_schema(arguments, introspector)
        elif name == "get_table_info":
            return _handle_get_table_info(arguments, introspector)
        elif name == "search_schema":
            return _handle_search_schema(arguments, introspector)
        elif name == "get_relationships":
            return _handle_get_relationships(arguments, introspector)
        elif name == "get_erd":
            return _handle_get_erd(arguments, introspector)
        raise ValueError(f"Unknown tool: {name}")


def _handle_get_schema(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    schema_name = arguments.get("schema_name")
    try:
        schema = introspector.get_full_schema(schema_name)
        return [TextContent(
            type="text",
            text=json.dumps(schema.model_dump(), indent=2, default=str),
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_get_table_info(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    table_name = arguments.get("table_name", "")
    schema_name = arguments.get("schema_name")
    try:
        info = introspector.get_table_info(table_name, schema_name)
        return [TextContent(
            type="text",
            text=json.dumps(info.model_dump(), indent=2, default=str),
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_search_schema(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    query = arguments.get("query", "")
    search_type = arguments.get("search_type", "both")

    results: dict[str, Any] = {"query": query}

    try:
        if search_type in ("tables", "both"):
            tables = introspector.search_tables(query)
            results["tables"] = [t.model_dump() for t in tables]

        if search_type in ("columns", "both"):
            columns = introspector.search_columns(query)
            results["columns"] = columns

        return [TextContent(
            type="text",
            text=json.dumps(results, indent=2, default=str),
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_get_relationships(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    schema_name = arguments.get("schema_name")
    try:
        relationships = introspector.get_relationships(schema_name)
        return [TextContent(
            type="text",
            text=json.dumps({"relationships": relationships}, indent=2),
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]


def _handle_get_erd(
    arguments: dict[str, Any],
    introspector: SchemaIntrospector,
) -> list[TextContent]:
    schema_name = arguments.get("schema_name")
    try:
        erd = introspector.get_erd_mermaid(schema_name)
        return [TextContent(
            type="text",
            text=erd,
        )]
    except Exception as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]
