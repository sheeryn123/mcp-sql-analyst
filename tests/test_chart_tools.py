"""Tests for chart generation."""

from __future__ import annotations

from pathlib import Path

import pytest

from src.analytics.charts import ChartGenerationError, ChartGenerator
from src.types import ChartConfig, ChartType


class TestChartGeneration:
    """Tests for chart generation with various chart types."""

    def _sample_data(self):
        columns = ["category", "sales", "profit"]
        rows = [
            ["Electronics", 15000, 4500],
            ["Clothing", 8000, 2400],
            ["Books", 3000, 900],
            ["Sports", 6000, 1800],
            ["Home", 5000, 1500],
        ]
        return columns, rows

    def test_bar_chart(self, chart_generator: ChartGenerator) -> None:
        columns, rows = self._sample_data()
        config = ChartConfig(
            chart_type=ChartType.BAR,
            title="Sales by Category",
            x_column="category",
            y_column="sales",
        )
        result = chart_generator.generate(config, columns, rows)
        assert Path(result.file_path).exists()
        assert result.chart_type == "bar"

    def test_line_chart(self, chart_generator: ChartGenerator) -> None:
        columns = ["month", "revenue"]
        rows = [[f"2024-{m:02d}", m * 1000 + 500] for m in range(1, 7)]
        config = ChartConfig(
            chart_type=ChartType.LINE,
            title="Monthly Revenue",
            x_column="month",
            y_column="revenue",
        )
        result = chart_generator.generate(config, columns, rows)
        assert Path(result.file_path).exists()
        assert result.chart_type == "line"

    def test_pie_chart(self, chart_generator: ChartGenerator) -> None:
        columns, rows = self._sample_data()
        config = ChartConfig(
            chart_type=ChartType.PIE,
            title="Sales Distribution",
            x_column="category",
            y_column="sales",
        )
        result = chart_generator.generate(config, columns, rows)
        assert Path(result.file_path).exists()

    def test_scatter_chart(self, chart_generator: ChartGenerator) -> None:
        columns, rows = self._sample_data()
        config = ChartConfig(
            chart_type=ChartType.SCATTER,
            title="Sales vs Profit",
            x_column="sales",
            y_column="profit",
        )
        result = chart_generator.generate(config, columns, rows)
        assert Path(result.file_path).exists()

    def test_histogram_chart(self, chart_generator: ChartGenerator) -> None:
        columns = ["price"]
        rows = [[29.99], [49.99], [79.99], [89.99], [99.99], [129.99], [249.99], [849.99], [999.99], [1299.99]]
        config = ChartConfig(
            chart_type=ChartType.HISTOGRAM,
            title="Price Distribution",
            x_column="price",
        )
        result = chart_generator.generate(config, columns, rows)
        assert Path(result.file_path).exists()

    def test_empty_data_raises(self, chart_generator: ChartGenerator) -> None:
        config = ChartConfig(chart_type=ChartType.BAR, title="Empty")
        with pytest.raises(ChartGenerationError, match="No data"):
            chart_generator.generate(config, ["col"], [])

    def test_no_columns_raises(self, chart_generator: ChartGenerator) -> None:
        config = ChartConfig(chart_type=ChartType.BAR, title="No Cols")
        with pytest.raises(ChartGenerationError, match="No column"):
            chart_generator.generate(config, [], [[1]])
