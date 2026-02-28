"""Tests for schema introspection engine."""

from __future__ import annotations

from src.database.introspector import SchemaIntrospector


class TestSchemaIntrospector:
    """Tests for database metadata extraction."""

    def test_list_table_names(self, introspector: SchemaIntrospector) -> None:
        names = introspector.get_table_names()
        assert "users" in names
        assert "products" in names
        assert "orders" in names
        assert "order_items" in names
        assert "reviews" in names
        assert "categories" in names

    def test_table_info_columns(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("products")
        col_names = [c.name for c in info.columns]
        assert "id" in col_names
        assert "name" in col_names
        assert "price" in col_names
        assert "category_id" in col_names

    def test_foreign_keys_detected(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("orders")
        if info.foreign_keys:
            fk = info.foreign_keys[0]
            assert fk.referred_table == "users"
            assert "user_id" in fk.constrained_columns

    def test_indexes_detected(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("orders")
        idx_names = [idx.name for idx in info.indexes]
        assert "idx_orders_user" in idx_names

    def test_search_tables(self, introspector: SchemaIntrospector) -> None:
        results = introspector.search_tables("prod")
        assert any(t.name == "products" for t in results)

    def test_search_columns(self, introspector: SchemaIntrospector) -> None:
        results = introspector.search_columns("email")
        assert any(r["table"] == "users" and r["column"] == "email" for r in results)

    def test_erd_generation(self, introspector: SchemaIntrospector) -> None:
        erd = introspector.get_erd_mermaid()
        assert "erDiagram" in erd
