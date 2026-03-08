"""Shared Pydantic models used across the application."""

from __future__ import annotations

import datetime
from enum import Enum
from typing import Any

from pydantic import BaseModel, Field


# ── Column & Table metadata ──────────────────────────────────────────

class ColumnInfo(BaseModel):
    """Metadata for a single database column."""

    name: str
    data_type: str
    nullable: bool = True
    primary_key: bool = False
    default: str | None = None
    autoincrement: bool = False
    comment: str | None = None


class ForeignKeyInfo(BaseModel):
    """Foreign key constraint information."""

    constrained_columns: list[str]
    referred_table: str
    referred_columns: list[str]
    name: str | None = None


class IndexInfo(BaseModel):
    """Index information."""

    name: str
    columns: list[str]
    unique: bool = False


class TableInfo(BaseModel):
    """Full metadata for a database table."""

    name: str
    schema_name: str | None = None
    columns: list[ColumnInfo] = Field(default_factory=list)
    primary_key: list[str] = Field(default_factory=list)
    foreign_keys: list[ForeignKeyInfo] = Field(default_factory=list)
    indexes: list[IndexInfo] = Field(default_factory=list)
    row_count: int | None = None
    comment: str | None = None


class SchemaInfo(BaseModel):
    """Full database schema."""

    tables: list[TableInfo] = Field(default_factory=list)
    database_type: str = ""
    database_name: str = ""


# ── Query results ────────────────────────────────────────────────────

class QueryResult(BaseModel):
    """Result of a SQL query execution."""

    columns: list[str] = Field(default_factory=list)
    rows: list[list[Any]] = Field(default_factory=list)
    row_count: int = 0
    execution_time_ms: float = 0.0
    truncated: bool = False
    query: str = ""


class QueryValidation(BaseModel):
    """Result of query validation."""

    is_valid: bool
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    query_type: str = ""
    estimated_cost: float = 0.0


class QueryExplanation(BaseModel):
    """Query execution plan."""

    plan: list[dict[str, Any]] = Field(default_factory=list)
    plan_text: str = ""
    estimated_rows: int | None = None
    estimated_cost: float | None = None


# ── Chart types ──────────────────────────────────────────────────────

class ChartType(str, Enum):
    """Supported chart types."""

    BAR = "bar"
    LINE = "line"
    PIE = "pie"
    SCATTER = "scatter"
    HISTOGRAM = "histogram"
    HEATMAP = "heatmap"


class ChartConfig(BaseModel):
    """Configuration for chart generation."""

    chart_type: ChartType
    title: str = "Chart"
    x_label: str = ""
    y_label: str = ""
    x_column: str = ""
    y_column: str = ""
    group_column: str | None = None
    width: float = 10.0
    height: float = 6.0
    color_scheme: str = "viridis"
    show_legend: bool = True
    show_grid: bool = True


class ChartResult(BaseModel):
    """Result of chart generation."""

    file_path: str
    chart_type: str
    title: str
    width: int = 0
    height: int = 0


# ── Statistics ───────────────────────────────────────────────────────

class ColumnStatistics(BaseModel):
    """Statistical summary of a column."""

    column_name: str
    data_type: str
    count: int = 0
    null_count: int = 0
    null_percentage: float = 0.0
    unique_count: int = 0
    unique_percentage: float = 0.0
    mean: float | None = None
    median: float | None = None
    std_dev: float | None = None
    min_value: Any = None
    max_value: Any = None
    q1: float | None = None
    q3: float | None = None
    most_common: list[dict[str, Any]] = Field(default_factory=list)


class TableStatistics(BaseModel):
    """Statistical summary of a table."""

    table_name: str
    row_count: int = 0
    column_count: int = 0
    columns: list[ColumnStatistics] = Field(default_factory=list)


class CorrelationResult(BaseModel):
    """Correlation analysis result."""

    column_a: str
    column_b: str
    correlation: float
    strength: str  # weak, moderate, strong


# ── Data Profiling ───────────────────────────────────────────────────

class ColumnProfile(BaseModel):
    """Detailed profile of a column."""

    column_name: str
    data_type: str
    inferred_type: str = ""
    completeness: float = 0.0
    uniqueness: float = 0.0
    count: int = 0
    null_count: int = 0
    unique_count: int = 0
    min_value: Any = None
    max_value: Any = None
    mean: float | None = None
    std_dev: float | None = None
    top_values: list[dict[str, Any]] = Field(default_factory=list)
    pattern_match: str | None = None


class TableProfile(BaseModel):
    """Full profile of a table."""

    table_name: str
    row_count: int = 0
    column_count: int = 0
    columns: list[ColumnProfile] = Field(default_factory=list)
    created_at: datetime.datetime = Field(default_factory=datetime.datetime.now)


# ── Anomaly Detection ────────────────────────────────────────────────

class AnomalyMethod(str, Enum):
    """Supported anomaly detection methods."""

    ZSCORE = "zscore"
    IQR = "iqr"
    ISOLATION_FOREST = "isolation_forest"


class AnomalyResult(BaseModel):
    """Result of anomaly detection on a column."""

    column_name: str
    method: str
    anomaly_count: int = 0
    total_count: int = 0
    anomaly_percentage: float = 0.0
    anomalies: list[dict[str, Any]] = Field(default_factory=list)
    threshold: float = 0.0


# ── Query Suggestions ───────────────────────────────────────────────

class QuerySuggestion(BaseModel):
    """A suggested SQL query."""

    title: str
    description: str
    sql: str
    category: str = "general"


# ── Cost Estimation ─────────────────────────────────────────────────

class CostEstimate(BaseModel):
    """Query cost estimation result."""

    total_score: float = 0.0
    factors: list[dict[str, Any]] = Field(default_factory=list)
    is_acceptable: bool = True
    recommendation: str = ""
