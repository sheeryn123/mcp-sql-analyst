"""Chart tools: generate_chart (bar, line, pie, scatter, histogram, heatmap)."""

from __future__ import annotations

import json
import logging
from typing import Any

from mcp.server import Server
from mcp.types import TextContent, Tool

from src.analytics.charts import ChartGenerationError, ChartGenerator
from src.database.executor import QueryExecutionError, QueryExecutor
from src.types import ChartConfig, ChartType

logger = logging.getLogger(__name__)


def register_chart_tools(
    server: Server,
    executor: QueryExecutor,
    chart_generator: ChartGenerator,
) -> None:
    """Register chart-related MCP tools."""

    @server.list_tools()
    async def list_chart_tools() -> list[Tool]:
        return [
            Tool(
                name="generate_chart",
                description=(
                    "Generate a chart visualization from a SQL query result. "
                    "Supports bar, line, pie, scatter, histogram, and heatmap charts."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "sql": {
                            "type": "string",
                            "description": "SQL query to generate data for the chart",
                        },
                        "chart_type": {
                            "type": "string",
                            "enum": ["bar", "line", "pie", "scatter", "histogram", "heatmap"],
                            "description": "Type of chart to generate",
                        },
                        "title": {
                            "type": "string",
                            "description": "Chart title",
                            "default": "Chart",
                        },
                        "x_column": {
                            "type": "string",
                            "description": "Column to use for x-axis",
                            "default": "",
                        },
                        "y_column": {
                            "type": "string",
                            "description": "Column to use for y-axis",
                            "default": "",
                        },
                        "x_label": {
                            "type": "string",
                            "description": "X-axis label",
                            "default": "",
                        },
                        "y_label": {
                            "type": "string",
                            "description": "Y-axis label",
                            "default": "",
                        },
                        "color_scheme": {
                            "type": "string",
                            "enum": ["viridis", "pastel", "bold", "ocean", "earth"],
                            "description": "Color palette",
                            "default": "viridis",
                        },
                        "width": {
                            "type": "number",
                            "description": "Chart width in inches",
                            "default": 10,
                        },
                        "height": {
                            "type": "number",
                            "description": "Chart height in inches",
                            "default": 6,
                        },
                    },
                    "required": ["sql", "chart_type"],
                },
            ),
        ]

    @server.call_tool()
    async def call_chart_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
        if name == "generate_chart":
            return _handle_generate_chart(arguments, executor, chart_generator)
        raise ValueError(f"Unknown tool: {name}")


def _handle_generate_chart(
    arguments: dict[str, Any],
    executor: QueryExecutor,
    chart_generator: ChartGenerator,
) -> list[TextContent]:
    sql = arguments.get("sql", "")
    chart_type_str = arguments.get("chart_type", "bar")

    try:
        chart_type = ChartType(chart_type_str)
    except ValueError:
        return [TextContent(
            type="text",
            text=json.dumps({
                "error": f"Invalid chart type: {chart_type_str}",
                "valid_types": [t.value for t in ChartType],
            }, indent=2),
        )]

    try:
        result = executor.execute(sql)
    except QueryExecutionError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": f"Query failed: {exc}"}, indent=2),
        )]

    if not result.rows:
        return [TextContent(
            type="text",
            text=json.dumps({"error": "Query returned no data"}, indent=2),
        )]

    config = ChartConfig(
        chart_type=chart_type,
        title=arguments.get("title", "Chart"),
        x_column=arguments.get("x_column", ""),
        y_column=arguments.get("y_column", ""),
        x_label=arguments.get("x_label", ""),
        y_label=arguments.get("y_label", ""),
        color_scheme=arguments.get("color_scheme", "viridis"),
        width=arguments.get("width", 10),
        height=arguments.get("height", 6),
    )

    try:
        chart_result = chart_generator.generate(config, result.columns, result.rows)
        return [TextContent(
            type="text",
            text=json.dumps({
                "file_path": chart_result.file_path,
                "chart_type": chart_result.chart_type,
                "title": chart_result.title,
                "data_rows": result.row_count,
            }, indent=2),
        )]
    except ChartGenerationError as exc:
        return [TextContent(
            type="text",
            text=json.dumps({"error": str(exc)}, indent=2),
        )]
