"""Tests for query suggestion generation."""

from __future__ import annotations

from src.database.introspector import SchemaIntrospector
from src.tools.suggestions import _generate_table_suggestions, _generate_schema_suggestions


class TestQuerySuggestions:
    """Tests for contextual query suggestion generation."""

    def test_table_suggestions_not_empty(self, introspector: SchemaIntrospector) -> None:
        table_info = introspector.get_table_info("products")
        suggestions = _generate_table_suggestions(table_info, "all")
        assert len(suggestions) > 0

    def test_exploration_suggestions(self, introspector: SchemaIntrospector) -> None:
        table_info = introspector.get_table_info("users")
        suggestions = _generate_table_suggestions(table_info, "exploration")
        assert any("Preview" in s.title or "Count" in s.title for s in suggestions)
        assert all(s.category == "exploration" for s in suggestions)

    def test_aggregation_suggestions(self, introspector: SchemaIntrospector) -> None:
        table_info = introspector.get_table_info("products")
        suggestions = _generate_table_suggestions(table_info, "aggregation")
        assert len(suggestions) > 0
        assert all(s.category == "aggregation" for s in suggestions)

    def test_join_suggestions_with_fks(self, introspector: SchemaIntrospector) -> None:
        table_info = introspector.get_table_info("orders")
        suggestions = _generate_table_suggestions(table_info, "joins")
        if table_info.foreign_keys:
            assert any(s.category == "joins" for s in suggestions)

    def test_schema_level_suggestions(self, introspector: SchemaIntrospector) -> None:
        schema = introspector.get_full_schema()
        suggestions = _generate_schema_suggestions(schema.tables, "all")
        assert len(suggestions) > 0

    def test_suggestion_has_sql(self, introspector: SchemaIntrospector) -> None:
        table_info = introspector.get_table_info("products")
        suggestions = _generate_table_suggestions(table_info, "all")
        for s in suggestions:
            assert s.sql
            assert s.title
            assert s.description
