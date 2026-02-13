"""Schema introspection engine for extracting database metadata."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import inspect, text
from sqlalchemy.engine import Inspector

from src.database.connector import ConnectionManager
from src.types import (
    ColumnInfo,
    ForeignKeyInfo,
    IndexInfo,
    SchemaInfo,
    TableInfo,
)

logger = logging.getLogger(__name__)


class SchemaIntrospector:
    """Introspects database schema: tables, columns, constraints, indexes, foreign keys."""

    def __init__(self, connection_manager: ConnectionManager) -> None:
        self._cm = connection_manager

    def _get_inspector(self) -> Inspector:
        return inspect(self._cm.engine)

    def get_table_names(self, schema: str | None = None) -> list[str]:
        """Return all table names in the database."""
        inspector = self._get_inspector()
        return sorted(inspector.get_table_names(schema=schema))

    def get_table_info(self, table_name: str, schema: str | None = None) -> TableInfo:
        """Get detailed metadata for a single table."""
        inspector = self._get_inspector()

        columns: list[ColumnInfo] = []
        for col in inspector.get_columns(table_name, schema=schema):
            columns.append(
                ColumnInfo(
                    name=col["name"],
                    data_type=str(col["type"]),
                    nullable=col.get("nullable", True),
                    primary_key=False,
                    default=str(col["default"]) if col.get("default") is not None else None,
                    autoincrement=col.get("autoincrement", False),
                    comment=col.get("comment"),
                )
            )

        pk_constraint = inspector.get_pk_constraint(table_name, schema=schema)
        pk_columns: list[str] = pk_constraint.get("constrained_columns", []) if pk_constraint else []

        for col in columns:
            if col.name in pk_columns:
                col.primary_key = True

        fks: list[ForeignKeyInfo] = []
        for fk in inspector.get_foreign_keys(table_name, schema=schema):
            fks.append(
                ForeignKeyInfo(
                    constrained_columns=fk.get("constrained_columns", []),
                    referred_table=fk.get("referred_table", ""),
                    referred_columns=fk.get("referred_columns", []),
                    name=fk.get("name"),
                )
            )

        indexes: list[IndexInfo] = []
        for idx in inspector.get_indexes(table_name, schema=schema):
            indexes.append(
                IndexInfo(
                    name=idx.get("name", ""),
                    columns=idx.get("column_names", []),
                    unique=idx.get("unique", False),
                )
            )

        row_count = self._get_row_count(table_name, schema)

        return TableInfo(
            name=table_name,
            schema_name=schema,
            columns=columns,
            primary_key=pk_columns,
            foreign_keys=fks,
            indexes=indexes,
            row_count=row_count,
            comment=inspector.get_table_comment(table_name, schema=schema).get("text"),
        )

    def get_full_schema(self, schema: str | None = None) -> SchemaInfo:
        """Get complete database schema."""
        table_names = self.get_table_names(schema)
        tables = [self.get_table_info(name, schema) for name in table_names]

        return SchemaInfo(
            tables=tables,
            database_type=self._cm.db_type,
            database_name=self._cm.database_name,
        )

    def search_tables(self, query: str, schema: str | None = None) -> list[TableInfo]:
        """Search tables by name substring match."""
        query_lower = query.lower()
        all_tables = self.get_table_names(schema)
        matches = [t for t in all_tables if query_lower in t.lower()]
        return [self.get_table_info(name, schema) for name in matches]

    def search_columns(
        self, query: str, schema: str | None = None
    ) -> list[dict[str, Any]]:
        """Search columns across all tables by name substring match."""
        query_lower = query.lower()
        results: list[dict[str, Any]] = []
        for table_name in self.get_table_names(schema):
            inspector = self._get_inspector()
            for col in inspector.get_columns(table_name, schema=schema):
                if query_lower in col["name"].lower():
                    results.append(
                        {
                            "table": table_name,
                            "column": col["name"],
                            "type": str(col["type"]),
                            "nullable": col.get("nullable", True),
                        }
                    )
        return results

    def get_relationships(self, schema: str | None = None) -> list[dict[str, Any]]:
        """Get all foreign key relationships across the database."""
        relationships: list[dict[str, Any]] = []
        for table_name in self.get_table_names(schema):
            inspector = self._get_inspector()
            for fk in inspector.get_foreign_keys(table_name, schema=schema):
                relationships.append(
                    {
                        "from_table": table_name,
                        "from_columns": fk.get("constrained_columns", []),
                        "to_table": fk.get("referred_table", ""),
                        "to_columns": fk.get("referred_columns", []),
                        "constraint_name": fk.get("name"),
                    }
                )
        return relationships

    def get_erd_mermaid(self, schema: str | None = None) -> str:
        """Generate Mermaid ERD diagram syntax."""
        full_schema = self.get_full_schema(schema)
        lines = ["erDiagram"]

        for table in full_schema.tables:
            lines.append(f"    {table.name} {{")
            for col in table.columns:
                pk_marker = "PK" if col.primary_key else ""
                fk_marker = ""
                for fk in table.foreign_keys:
                    if col.name in fk.constrained_columns:
                        fk_marker = "FK"
                        break
                marker = pk_marker or fk_marker
                dtype = col.data_type.replace("(", "_").replace(")", "").replace(",", "_")
                if marker:
                    lines.append(f"        {dtype} {col.name} {marker}")
                else:
                    lines.append(f"        {dtype} {col.name}")
            lines.append("    }")

        relationships = self.get_relationships(schema)
        for rel in relationships:
            from_t = rel["from_table"]
            to_t = rel["to_table"]
            label = ", ".join(rel["from_columns"])
            lines.append(f"    {to_t} ||--o{{ {from_t} : \"{label}\"")

        return "\n".join(lines)

    def _get_row_count(self, table_name: str, schema: str | None = None) -> int | None:
        """Get approximate row count for a table."""
        try:
            qualified = f"{schema}.{table_name}" if schema else table_name
            with self._cm.connect() as conn:
                result = conn.execute(text(f"SELECT COUNT(*) FROM {qualified}"))  # noqa: S608
                row = result.fetchone()
                return int(row[0]) if row else None
        except Exception as exc:
            logger.warning("Could not get row count for %s: %s", table_name, exc)
            return None
