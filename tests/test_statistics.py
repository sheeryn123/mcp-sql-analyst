"""Tests for statistical analysis functions."""

from __future__ import annotations

from src.analytics.statistics import StatisticsEngine


class TestColumnStatistics:
    """Tests for single column statistics."""

    def test_numeric_stats(self, stats_engine: StatisticsEngine) -> None:
        values = [10, 20, 30, 40, 50]
        stats = stats_engine.compute_column_stats("test_col", values, "integer")
        assert stats.count == 5
        assert stats.mean == 30.0
        assert stats.median == 30.0
        assert stats.min_value == 10.0
        assert stats.max_value == 50.0
        assert stats.null_count == 0

    def test_stats_with_nulls(self, stats_engine: StatisticsEngine) -> None:
        values = [10, None, 30, None, 50]
        stats = stats_engine.compute_column_stats("test_col", values)
        assert stats.null_count == 2
        assert stats.null_percentage == 40.0
        assert stats.mean is not None

    def test_string_stats(self, stats_engine: StatisticsEngine) -> None:
        values = ["apple", "banana", "apple", "cherry", "apple"]
        stats = stats_engine.compute_column_stats("fruit", values)
        assert stats.unique_count == 3
        assert stats.most_common[0]["value"] == "apple"
        assert stats.most_common[0]["count"] == 3

    def test_empty_values(self, stats_engine: StatisticsEngine) -> None:
        values: list = []
        stats = stats_engine.compute_column_stats("empty", values)
        assert stats.count == 0
        assert stats.mean is None

    def test_quartiles(self, stats_engine: StatisticsEngine) -> None:
        values = list(range(1, 101))
        stats = stats_engine.compute_column_stats("seq", values)
        assert stats.q1 is not None
        assert stats.q3 is not None
        assert stats.q1 < stats.median < stats.q3  # type: ignore


class TestCorrelation:
    """Tests for correlation analysis."""

    def test_perfect_positive_correlation(self, stats_engine: StatisticsEngine) -> None:
        a = [1, 2, 3, 4, 5]
        b = [10, 20, 30, 40, 50]
        result = stats_engine.compute_correlation("a", a, "b", b)
        assert abs(result.correlation - 1.0) < 0.001
        assert result.strength == "strong"

    def test_perfect_negative_correlation(self, stats_engine: StatisticsEngine) -> None:
        a = [1, 2, 3, 4, 5]
        b = [50, 40, 30, 20, 10]
        result = stats_engine.compute_correlation("a", a, "b", b)
        assert abs(result.correlation - (-1.0)) < 0.001
        assert result.strength == "strong"

    def test_no_correlation(self, stats_engine: StatisticsEngine) -> None:
        a = [1, 2, 3, 4, 5]
        b = [3, 1, 4, 1, 5]
        result = stats_engine.compute_correlation("a", a, "b", b)
        assert abs(result.correlation) < 0.7

    def test_insufficient_data(self, stats_engine: StatisticsEngine) -> None:
        result = stats_engine.compute_correlation("a", [1], "b", [2])
        assert result.strength == "insufficient_data"

    def test_all_correlations(self, stats_engine: StatisticsEngine) -> None:
        columns = ["a", "b", "c"]
        rows = [
            [1, 10, 100],
            [2, 20, 200],
            [3, 30, 300],
        ]
        results = stats_engine.compute_all_correlations(columns, rows)
        assert len(results) == 3


class TestDistribution:
    """Tests for frequency distribution computation."""

    def test_numeric_distribution(self, stats_engine: StatisticsEngine) -> None:
        values = [1, 2, 2, 3, 3, 3, 4, 4, 5]
        dist = stats_engine.compute_distribution(values)
        assert dist["type"] == "numeric"
        assert len(dist["bins"]) > 0
        assert len(dist["counts"]) > 0

    def test_categorical_distribution(self, stats_engine: StatisticsEngine) -> None:
        values = ["a", "b", "b", "c", "c", "c"]
        dist = stats_engine.compute_distribution(values)
        assert dist["type"] == "categorical"

    def test_empty_distribution(self, stats_engine: StatisticsEngine) -> None:
        dist = stats_engine.compute_distribution([None, None])
        assert dist["type"] == "empty"
