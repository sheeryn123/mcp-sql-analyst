"""Configuration management using Pydantic settings."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class DatabaseSettings(BaseSettings):
    """Database connection settings."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    database_url: str = Field(
        default="sqlite:///data/sample.db",
        description="SQLAlchemy database connection URL",
    )
    read_only: bool = Field(default=True, description="Enforce read-only queries")
    max_rows: int = Field(default=1000, ge=1, le=100000, description="Maximum rows returned")
    query_timeout_seconds: int = Field(default=30, ge=1, le=300, description="Query timeout")
    max_query_complexity: int = Field(
        default=50, ge=1, le=200, description="Maximum query complexity score"
    )
    pool_size: int = Field(default=5, ge=1, le=50, description="Connection pool size")
    pool_recycle: int = Field(default=3600, description="Connection recycle time in seconds")

    @field_validator("database_url")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        allowed_schemes = ("postgresql", "mysql", "sqlite", "duckdb")
        scheme = v.split("://")[0].split("+")[0]
        if scheme not in allowed_schemes:
            raise ValueError(
                f"Unsupported database scheme '{scheme}'. "
                f"Supported: {', '.join(allowed_schemes)}"
            )
        return v

    @property
    def db_type(self) -> str:
        return self.database_url.split("://")[0].split("+")[0]


class SafetySettings(BaseSettings):
    """Safety and access control settings."""

    model_config = SettingsConfigDict(env_prefix="", env_file=".env", extra="ignore")

    allowed_tables: str = Field(default="", description="Comma-separated allowed tables (empty=all)")
    blocked_tables: str = Field(default="", description="Comma-separated blocked tables")
    blocked_columns: str = Field(
        default="password,secret,token,api_key,ssn",
        description="Comma-separated blocked column names",
    )

    @property
    def allowed_table_list(self) -> list[str]:
        return [t.strip() for t in self.allowed_tables.split(",") if t.strip()]

    @property
    def blocked_table_list(self) -> list[str]:
        return [t.strip() for t in self.blocked_tables.split(",") if t.strip()]

    @property
    def blocked_column_list(self) -> list[str]:
        return [c.strip() for c in self.blocked_columns.split(",") if c.strip()]


class ChartSettings(BaseSettings):
    """Chart generation settings."""

    model_config = SettingsConfigDict(env_prefix="CHART_", env_file=".env", extra="ignore")

    output_dir: str = Field(default="./charts", description="Chart output directory")
    dpi: int = Field(default=150, ge=72, le=600, description="Chart resolution")
    default_width: float = Field(default=10.0, ge=4.0, le=30.0, description="Default width")
    default_height: float = Field(default=6.0, ge=3.0, le=20.0, description="Default height")

    def ensure_output_dir(self) -> Path:
        path = Path(self.output_dir)
        path.mkdir(parents=True, exist_ok=True)
        return path


class ServerSettings(BaseSettings):
    """MCP server settings."""

    model_config = SettingsConfigDict(env_prefix="SERVER_", env_file=".env", extra="ignore")

    name: str = Field(default="mcp-sql-analyst", description="Server name")
    host: str = Field(default="0.0.0.0", description="Server bind host")
    port: int = Field(default=8080, ge=1, le=65535, description="Server bind port")
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = Field(
        default="INFO", description="Log level"
    )


class AppConfig:
    """Aggregated application configuration."""

    def __init__(self) -> None:
        self.database = DatabaseSettings()
        self.safety = SafetySettings()
        self.chart = ChartSettings()
        self.server = ServerSettings()


def get_config() -> AppConfig:
    """Create and return application configuration."""
    return AppConfig()
