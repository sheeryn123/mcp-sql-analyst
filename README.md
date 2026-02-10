# mcp-sql-analyst

Natural Language Database Analytics MCP Server — lets LLMs query, analyze, and visualize any SQL database through natural language.

## Features

- **Multi-database support**: PostgreSQL, MySQL, SQLite, DuckDB via SQLAlchemy
- **Safe query execution**: Read-only mode, SQL injection prevention, query cost estimation
- **Schema introspection**: Tables, columns, types, constraints, foreign keys, ERD generation
- **Statistical analysis**: Descriptive stats, correlation, distribution analysis
- **Data profiling**: Completeness, uniqueness, value distributions, type inference
- **Anomaly detection**: Z-score, IQR, and Isolation Forest methods
- **Chart generation**: Bar, line, pie, scatter, histogram, heatmap via matplotlib
- **Query suggestions**: Context-aware query suggestions based on schema

## Quick Start

```bash
# Install
pip install -e ".[dev]"

# Configure
cp .env.example .env
# Edit .env with your database URL

# Run
mcp-sql-analyst

# Test
pytest
```

## Docker

```bash
docker-compose up
```

## MCP Tools

| Tool | Description |
|------|-------------|
| `query_database` | Execute SQL with safety checks |
| `explain_query` | Get query execution plan |
| `validate_query` | Dry-run validation |
| `get_schema` | Full database schema |
| `get_table_info` | Detailed table metadata |
| `search_schema` | Search tables/columns by name |
| `get_relationships` | Foreign key relationships |
| `get_erd` | Entity-relationship diagram (Mermaid) |
| `get_table_stats` | Table statistics |
| `get_sample_data` | Sample rows from a table |
| `generate_chart` | Create visualizations |
| `suggest_queries` | AI-powered query suggestions |

## Configuration

All settings via environment variables or `.env` file. See `.env.example`.
