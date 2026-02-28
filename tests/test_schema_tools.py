"""Tests for schema introspection, search, relationships, and ERD."""

from __future__ import annotations

from src.database.introspector import SchemaIntrospector


class TestGetSchema:
    """Tests for full schema retrieval."""

    def test_get_full_schema(self, introspector: SchemaIntrospector) -> None:
        schema = introspector.get_full_schema()
        assert len(schema.tables) == 6
        table_names = {t.name for t in schema.tables}
        assert "users" in table_names
        assert "products" in table_names
        assert "orders" in table_names

    def test_schema_has_database_type(self, introspector: SchemaIntrospector) -> None:
        schema = introspector.get_full_schema()
        assert schema.database_type == "sqlite"


class TestGetTableInfo:
    """Tests for detailed table metadata."""

    def test_get_users_table(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("users")
        assert info.name == "users"
        col_names = {c.name for c in info.columns}
        assert "email" in col_names
        assert "first_name" in col_names
        assert "id" in col_names

    def test_column_types(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("products")
        price_col = next(c for c in info.columns if c.name == "price")
        assert "REAL" in price_col.data_type.upper() or "real" in price_col.data_type.lower()

    def test_primary_key_detected(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("users")
        assert "id" in info.primary_key

    def test_row_count(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("users")
        assert info.row_count == 5

    def test_indexes(self, introspector: SchemaIntrospector) -> None:
        info = introspector.get_table_info("products")
        idx_names = {idx.name for idx in info.indexes}
        assert "idx_products_category" in idx_names


class TestSearchSchema:
    """Tests for schema search."""

    def test_search_tables_by_name(self, introspector: SchemaIntrospector) -> None:
        results = introspector.search_tables("order")
        names = {t.name for t in results}
        assert "orders" in names
        assert "order_items" in names

    def test_search_columns_by_name(self, introspector: SchemaIntrospector) -> None:
        results = introspector.search_columns("price")
        assert len(results) >= 2
        tables_with_price = {r["table"] for r in results}
        assert "products" in tables_with_price
        assert "order_items" in tables_with_price

    def test_search_no_results(self, introspector: SchemaIntrospector) -> None:
        results = introspector.search_tables("nonexistent_xyz")
        assert len(results) == 0


class TestRelationships:
    """Tests for foreign key relationship discovery."""

    def test_get_relationships(self, introspector: SchemaIntrospector) -> None:
        rels = introspector.get_relationships()
        assert len(rels) > 0
        from_tables = {r["from_table"] for r in rels}
        assert "orders" in from_tables or "order_items" in from_tables

    def test_relationship_structure(self, introspector: SchemaIntrospector) -> None:
        rels = introspector.get_relationships()
        for rel in rels:
            assert "from_table" in rel
            assert "to_table" in rel
            assert "from_columns" in rel
            assert "to_columns" in rel


class TestERD:
    """Tests for ERD generation."""

    def test_erd_mermaid_output(self, introspector: SchemaIntrospector) -> None:
        erd = introspector.get_erd_mermaid()
        assert erd.startswith("erDiagram")
        assert "users" in erd
        assert "products" in erd
        assert "orders" in erd
