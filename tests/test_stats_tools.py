"""Tests for table stats and sample data."""

from __future__ import annotations

from src.analytics.statistics import StatisticsEngine
from src.database.executor import QueryExecutor


class TestTableStats:
    """Tests for statistical summaries."""

    def test_compute_table_stats(self, executor: QueryExecutor, stats_engine: StatisticsEngine) -> None:
        result = executor.execute("SELECT * FROM products")
        stats = stats_engine.compute_table_stats("products", result.columns, result.rows)
        assert stats.table_name == "products"
        assert stats.row_count == 7
        assert stats.column_count == len(result.columns)

    def test_numeric_column_stats(self, executor: QueryExecutor, stats_engine: StatisticsEngine) -> None:
        result = executor.execute("SELECT price FROM products")
        stats = stats_engine.compute_table_stats("products", result.columns, result.rows)
        price_stats = stats.columns[0]
        assert price_stats.mean is not None
        assert price_stats.median is not None
        assert price_stats.std_dev is not None
        assert price_stats.min_value is not None
        assert price_stats.max_value is not None

    def test_null_tracking(self, executor: QueryExecutor, stats_engine: StatisticsEngine) -> None:
        result = executor.execute("SELECT cost FROM products")
        stats = stats_engine.compute_table_stats("products", result.columns, result.rows)
        cost_stats = stats.columns[0]
        assert cost_stats.null_count >= 0

    def test_most_common_values(self, executor: QueryExecutor, stats_engine: StatisticsEngine) -> None:
        result = executor.execute("SELECT country FROM users")
        stats = stats_engine.compute_table_stats("users", result.columns, result.rows)
        country_stats = stats.columns[0]
        assert len(country_stats.most_common) > 0


class TestSampleData:
    """Tests for getting sample data."""

    def test_get_sample_data(self, executor: QueryExecutor) -> None:
        result = executor.get_sample_data("users", limit=3)
        assert result.row_count <= 3
        assert "email" in result.columns

    def test_sample_data_respects_limit(self, executor: QueryExecutor) -> None:
        result = executor.get_sample_data("products", limit=2)
        assert result.row_count <= 2

    def test_sample_data_all_columns(self, executor: QueryExecutor) -> None:
        result = executor.get_sample_data("orders")
        assert len(result.columns) >= 5
