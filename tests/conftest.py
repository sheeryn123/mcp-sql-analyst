"""Shared test fixtures: in-memory SQLite database with seed data."""

from __future__ import annotations

import sqlite3
from typing import Generator

import pytest
from sqlalchemy import create_engine, event, text
from sqlalchemy.engine import Engine
from sqlalchemy.pool import StaticPool

from src.analytics.charts import ChartGenerator
from src.analytics.statistics import StatisticsEngine
from src.analytics.profiler import DataProfiler
from src.analytics.anomaly import AnomalyDetector
from src.config import ChartSettings, DatabaseSettings, SafetySettings
from src.database.connector import ConnectionManager
from src.database.executor import QueryExecutor
from src.database.introspector import SchemaIntrospector
from src.database.validator import QueryValidator
from src.safety.access_control import AccessController
from src.safety.cost_estimator import CostEstimator
from src.safety.sanitizer import SQLSanitizer


SCHEMA_SQL = """
CREATE TABLE categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    description TEXT,
    parent_id INTEGER REFERENCES categories(id),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    email TEXT NOT NULL UNIQUE,
    username TEXT NOT NULL UNIQUE,
    first_name TEXT,
    last_name TEXT,
    password_hash TEXT NOT NULL,
    phone TEXT,
    city TEXT,
    country TEXT DEFAULT 'US',
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT,
    price REAL NOT NULL,
    cost REAL,
    sku TEXT UNIQUE,
    category_id INTEGER REFERENCES categories(id),
    stock_quantity INTEGER DEFAULT 0,
    weight REAL,
    is_active INTEGER DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE orders (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    status TEXT DEFAULT 'pending',
    total_amount REAL NOT NULL DEFAULT 0,
    shipping_city TEXT,
    shipping_country TEXT,
    payment_method TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE order_items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    order_id INTEGER NOT NULL REFERENCES orders(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    quantity INTEGER NOT NULL,
    unit_price REAL NOT NULL,
    total_price REAL NOT NULL
);

CREATE TABLE reviews (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    product_id INTEGER NOT NULL REFERENCES products(id),
    rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
    title TEXT,
    body TEXT,
    is_verified INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(user_id, product_id)
);

CREATE INDEX idx_products_category ON products(category_id);
CREATE INDEX idx_orders_user ON orders(user_id);
CREATE INDEX idx_order_items_order ON order_items(order_id);
CREATE INDEX idx_reviews_product ON reviews(product_id);
"""

SEED_SQL = """
INSERT INTO categories (name, description) VALUES
    ('Electronics', 'Electronic devices'),
    ('Clothing', 'Apparel and fashion'),
    ('Books', 'Physical and digital books');

INSERT INTO categories (name, description, parent_id) VALUES
    ('Smartphones', 'Mobile phones', 1),
    ('Laptops', 'Laptop computers', 1);

INSERT INTO users (email, username, first_name, last_name, password_hash, phone, city, country) VALUES
    ('alice@example.com', 'alice_w', 'Alice', 'Williams', 'hash1', '+1-555-0101', 'New York', 'US'),
    ('bob@example.com', 'bob_j', 'Bob', 'Johnson', 'hash2', '+1-555-0102', 'Los Angeles', 'US'),
    ('carol@example.com', 'carol_s', 'Carol', 'Smith', 'hash3', '+44-20-7946', 'London', 'UK'),
    ('dave@example.com', 'dave_b', 'Dave', 'Brown', 'hash4', '+1-555-0104', 'Chicago', 'US'),
    ('eve@example.com', 'eve_d', 'Eve', 'Davis', 'hash5', '+49-30-1234', 'Berlin', 'DE');

INSERT INTO products (name, description, price, cost, sku, category_id, stock_quantity, weight) VALUES
    ('iPhone 15', 'Apple smartphone', 999.99, 650.00, 'IPH15', 4, 150, 0.19),
    ('Galaxy S24', 'Samsung phone', 849.99, 550.00, 'GS24', 4, 200, 0.17),
    ('MacBook Air', 'Apple laptop', 1299.99, 900.00, 'MBA', 5, 75, 1.24),
    ('T-Shirt', 'Cotton tee', 29.99, 8.00, 'TSH01', 2, 500, 0.20),
    ('Running Shoes', 'Sport shoes', 89.99, 35.00, 'RSH01', 2, 300, 0.65),
    ('Python Book', 'Programming book', 44.99, 15.00, 'PYB01', 3, 250, 0.60),
    ('Earbuds', 'Wireless earbuds', 79.99, 25.00, 'EB01', 1, 350, 0.05);

INSERT INTO orders (user_id, status, total_amount, shipping_city, shipping_country, payment_method) VALUES
    (1, 'delivered', 1079.98, 'New York', 'US', 'credit_card'),
    (2, 'delivered', 849.99, 'Los Angeles', 'US', 'paypal'),
    (3, 'shipped', 1329.98, 'London', 'UK', 'credit_card'),
    (4, 'processing', 119.98, 'Chicago', 'US', 'debit_card'),
    (5, 'pending', 89.99, 'Berlin', 'DE', 'credit_card');

INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) VALUES
    (1, 1, 1, 999.99, 999.99),
    (1, 7, 1, 79.99, 79.99),
    (2, 2, 1, 849.99, 849.99),
    (3, 3, 1, 1299.99, 1299.99),
    (3, 4, 1, 29.99, 29.99),
    (4, 4, 2, 29.99, 59.98),
    (4, 5, 1, 59.99, 59.99),
    (5, 5, 1, 89.99, 89.99);

INSERT INTO reviews (user_id, product_id, rating, title, body, is_verified) VALUES
    (1, 1, 5, 'Amazing phone', 'Best phone ever.', 1),
    (2, 2, 4, 'Great value', 'Happy with this.', 1),
    (3, 3, 5, 'Perfect laptop', 'Love the battery.', 1),
    (4, 4, 3, 'OK shirt', 'Decent quality.', 1),
    (5, 5, 4, 'Good shoes', 'Comfortable.', 1),
    (1, 7, 4, 'Nice earbuds', 'Clear sound.', 1),
    (2, 6, 5, 'Great book', 'Well written.', 0);
"""


@pytest.fixture(scope="session")
def db_engine() -> Generator[Engine, None, None]:
    """Create an in-memory SQLite engine with schema and seed data."""
    engine = create_engine(
        "sqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )

    @event.listens_for(engine, "connect")
    def _set_pragma(dbapi_conn, _rec):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    with engine.connect() as conn:
        for stmt in SCHEMA_SQL.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                conn.execute(text(stmt))
        for stmt in SEED_SQL.strip().split(";"):
            stmt = stmt.strip()
            if stmt:
                conn.execute(text(stmt))
        conn.commit()

    yield engine
    engine.dispose()


@pytest.fixture
def db_settings() -> DatabaseSettings:
    """Database settings for tests."""
    return DatabaseSettings(
        database_url="sqlite:///:memory:",
        read_only=True,
        max_rows=100,
        query_timeout_seconds=10,
        max_query_complexity=50,
    )


@pytest.fixture
def safety_settings() -> SafetySettings:
    """Safety settings for tests."""
    return SafetySettings(
        allowed_tables="",
        blocked_tables="secrets",
        blocked_columns="password_hash,ssn",
    )


@pytest.fixture
def chart_settings(tmp_path) -> ChartSettings:
    """Chart settings for tests."""
    return ChartSettings(
        output_dir=str(tmp_path / "charts"),
        dpi=72,
        default_width=8,
        default_height=5,
    )


@pytest.fixture
def connection_manager(db_engine, db_settings) -> ConnectionManager:
    """Connection manager using the shared test engine."""
    cm = ConnectionManager(db_settings)
    cm._engine = db_engine
    return cm


@pytest.fixture
def validator(db_settings) -> QueryValidator:
    return QueryValidator(db_settings)


@pytest.fixture
def executor(connection_manager, validator, db_settings) -> QueryExecutor:
    return QueryExecutor(connection_manager, validator, db_settings)


@pytest.fixture
def introspector(connection_manager) -> SchemaIntrospector:
    return SchemaIntrospector(connection_manager)


@pytest.fixture
def sanitizer() -> SQLSanitizer:
    return SQLSanitizer(allow_writes=False)


@pytest.fixture
def access_controller(safety_settings) -> AccessController:
    return AccessController(safety_settings)


@pytest.fixture
def cost_estimator() -> CostEstimator:
    return CostEstimator(max_cost=50.0)


@pytest.fixture
def stats_engine() -> StatisticsEngine:
    return StatisticsEngine()


@pytest.fixture
def chart_generator(chart_settings) -> ChartGenerator:
    return ChartGenerator(chart_settings)


@pytest.fixture
def profiler() -> DataProfiler:
    return DataProfiler()


@pytest.fixture
def anomaly_detector() -> AnomalyDetector:
    return AnomalyDetector()
