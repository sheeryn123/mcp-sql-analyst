"""MCP server setup, tool/resource registration, and main entry point."""

from __future__ import annotations

import asyncio
import logging
import sys

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Resource, TextContent

from src.analytics.charts import ChartGenerator
from src.analytics.statistics import StatisticsEngine
from src.config import get_config
from src.database.connector import ConnectionManager
from src.database.executor import QueryExecutor
from src.database.introspector import SchemaIntrospector
from src.database.validator import QueryValidator
from src.safety.access_control import AccessController
from src.safety.sanitizer import SQLSanitizer
from src.tools.charts import register_chart_tools
from src.tools.query import register_query_tools
from src.tools.schema import register_schema_tools
from src.tools.stats import register_stats_tools
from src.tools.suggestions import register_suggestion_tools

logger = logging.getLogger(__name__)


def create_server() -> tuple[Server, ConnectionManager]:
    """Create and configure the MCP server with all tools and resources."""
    config = get_config()

    logging.basicConfig(
        level=getattr(logging, config.server.log_level),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        stream=sys.stderr,
    )

    server = Server(config.server.name)

    connection_manager = ConnectionManager(config.database)
    validator = QueryValidator(config.database)
    executor = QueryExecutor(connection_manager, validator, config.database)
    introspector = SchemaIntrospector(connection_manager)
    sanitizer = SQLSanitizer(allow_writes=not config.database.read_only)
    access_controller = AccessController(config.safety)
    chart_generator = ChartGenerator(config.chart)
    stats_engine = StatisticsEngine()

    register_query_tools(server, executor, sanitizer, access_controller)
    register_schema_tools(server, introspector)
    register_stats_tools(server, executor, introspector, stats_engine)
    register_chart_tools(server, executor, chart_generator)
    register_suggestion_tools(server, introspector)

    @server.list_resources()
    async def list_resources() -> list[Resource]:
        return [
            Resource(
                uri="db://schema",
                name="Database Schema",
                description="Complete database schema with tables, columns, and relationships",
                mimeType="application/json",
            ),
            Resource(
                uri="db://status",
                name="Database Status",
                description="Database connection status and server info",
                mimeType="application/json",
            ),
        ]

    @server.read_resource()
    async def read_resource(uri: str) -> str:
        import json

        if str(uri) == "db://schema":
            schema = introspector.get_full_schema()
            return json.dumps(schema.model_dump(), indent=2, default=str)
        elif str(uri) == "db://status":
            is_connected = connection_manager.test_connection()
            version = connection_manager.get_server_version() if is_connected else "N/A"
            return json.dumps({
                "connected": is_connected,
                "database_type": config.database.db_type,
                "database_name": connection_manager.database_name,
                "server_version": version,
                "read_only": config.database.read_only,
                "max_rows": config.database.max_rows,
                "query_timeout": config.database.query_timeout_seconds,
            }, indent=2)
        raise ValueError(f"Unknown resource: {uri}")

    logger.info(
        "MCP SQL Analyst server created: db=%s, read_only=%s",
        config.database.db_type,
        config.database.read_only,
    )

    return server, connection_manager


async def run_server() -> None:
    """Run the MCP server using stdio transport."""
    server, connection_manager = create_server()

    try:
        async with stdio_server() as (read_stream, write_stream):
            await server.run(read_stream, write_stream, server.create_initialization_options())
    finally:
        connection_manager.dispose()


def main() -> None:
    """Main entry point."""
    asyncio.run(run_server())


if __name__ == "__main__":
    main()
