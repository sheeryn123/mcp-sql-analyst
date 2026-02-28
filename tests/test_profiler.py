"""Tests for data profiling functionality."""

from __future__ import annotations

from src.analytics.profiler import DataProfiler


class TestColumnProfiling:
    """Tests for single column profiling."""

    def test_numeric_column(self, profiler: DataProfiler) -> None:
        values = [10.5, 20.3, 30.1, 40.7, 50.9]
        profile = profiler.profile_column("price", values, "REAL")
        assert profile.completeness == 1.0
        assert profile.uniqueness == 1.0
        assert profile.mean is not None
        assert profile.min_value is not None
        assert profile.max_value is not None

    def test_column_with_nulls(self, profiler: DataProfiler) -> None:
        values = [1, None, 3, None, 5]
        profile = profiler.profile_column("val", values)
        assert profile.null_count == 2
        assert profile.completeness == 0.6

    def test_string_column(self, profiler: DataProfiler) -> None:
        values = ["alice", "bob", "carol", "dave", "eve"]
        profile = profiler.profile_column("name", values)
        assert profile.unique_count == 5
        assert profile.uniqueness == 1.0

    def test_email_type_inference(self, profiler: DataProfiler) -> None:
        values = ["a@b.com", "c@d.org", "e@f.net", "g@h.io", "i@j.co"]
        profile = profiler.profile_column("email", values)
        assert profile.inferred_type == "email"

    def test_date_type_inference(self, profiler: DataProfiler) -> None:
        values = ["2024-01-01", "2024-02-15", "2024-03-20", "2024-04-10", "2024-05-05"]
        profile = profiler.profile_column("created", values)
        assert profile.inferred_type == "date"

    def test_integer_type_inference(self, profiler: DataProfiler) -> None:
        values = [1, 2, 3, 4, 5]
        profile = profiler.profile_column("id", values)
        assert profile.inferred_type == "integer"

    def test_boolean_type_inference(self, profiler: DataProfiler) -> None:
        values = ["true", "false", "true", "false", "true"]
        profile = profiler.profile_column("flag", values)
        assert profile.inferred_type == "boolean"

    def test_empty_column(self, profiler: DataProfiler) -> None:
        profile = profiler.profile_column("empty", [])
        assert profile.inferred_type == "empty"
        assert profile.count == 0

    def test_top_values(self, profiler: DataProfiler) -> None:
        values = ["a", "b", "a", "c", "a", "b"]
        profile = profiler.profile_column("letter", values)
        assert len(profile.top_values) > 0
        assert profile.top_values[0]["value"] == "a"


class TestTableProfiling:
    """Tests for full table profiling."""

    def test_profile_table(self, profiler: DataProfiler) -> None:
        columns = ["id", "name", "price"]
        rows = [
            [1, "Widget", 10.99],
            [2, "Gadget", 24.99],
            [3, "Doohickey", 5.49],
        ]
        profile = profiler.profile_table("products", columns, rows)
        assert profile.table_name == "products"
        assert profile.row_count == 3
        assert profile.column_count == 3
        assert len(profile.columns) == 3


class TestDataQuality:
    """Tests for quality assessment."""

    def test_quality_score(self, profiler: DataProfiler) -> None:
        columns = ["id", "name", "value"]
        rows = [
            [1, "a", 10],
            [2, "b", 20],
            [3, "c", 30],
        ]
        quality = profiler.assess_quality("test", columns, rows)
        assert quality["quality_score"] > 0
        assert quality["overall_completeness"] == 1.0

    def test_quality_with_nulls(self, profiler: DataProfiler) -> None:
        columns = ["id", "name", "value"]
        rows = [
            [1, "a", None],
            [2, None, None],
            [3, "c", 30],
        ]
        quality = profiler.assess_quality("test", columns, rows)
        assert quality["overall_completeness"] < 1.0
        assert len(quality["low_completeness_columns"]) > 0
