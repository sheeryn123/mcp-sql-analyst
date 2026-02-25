"""Create and seed a SQLite database with sample e-commerce data."""

from __future__ import annotations

import sqlite3
import sys
from pathlib import Path


def create_schema(conn: sqlite3.Connection) -> None:
    """Create the e-commerce database schema."""
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT,
            parent_id INTEGER REFERENCES categories(id),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            username TEXT NOT NULL UNIQUE,
            first_name TEXT,
            last_name TEXT,
            password_hash TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            city TEXT,
            country TEXT DEFAULT 'US',
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT,
            price REAL NOT NULL CHECK (price >= 0),
            cost REAL CHECK (cost >= 0),
            sku TEXT UNIQUE,
            category_id INTEGER REFERENCES categories(id),
            stock_quantity INTEGER DEFAULT 0 CHECK (stock_quantity >= 0),
            weight REAL,
            is_active INTEGER DEFAULT 1,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL REFERENCES users(id),
            status TEXT DEFAULT 'pending' CHECK (status IN ('pending', 'processing', 'shipped', 'delivered', 'cancelled')),
            total_amount REAL NOT NULL DEFAULT 0,
            shipping_address TEXT,
            shipping_city TEXT,
            shipping_country TEXT,
            payment_method TEXT,
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL REFERENCES orders(id) ON DELETE CASCADE,
            product_id INTEGER NOT NULL REFERENCES products(id),
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            unit_price REAL NOT NULL,
            total_price REAL NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS reviews (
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

        CREATE INDEX IF NOT EXISTS idx_products_category ON products(category_id);
        CREATE INDEX IF NOT EXISTS idx_orders_user ON orders(user_id);
        CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);
        CREATE INDEX IF NOT EXISTS idx_order_items_order ON order_items(order_id);
        CREATE INDEX IF NOT EXISTS idx_order_items_product ON order_items(product_id);
        CREATE INDEX IF NOT EXISTS idx_reviews_product ON reviews(product_id);
        CREATE INDEX IF NOT EXISTS idx_reviews_user ON reviews(user_id);
    """)


def seed_data(conn: sqlite3.Connection) -> None:
    """Insert sample data."""
    cursor = conn.cursor()

    # Categories
    categories = [
        ("Electronics", "Electronic devices and accessories", None),
        ("Clothing", "Apparel and fashion items", None),
        ("Books", "Physical and digital books", None),
        ("Home & Garden", "Home improvement and garden supplies", None),
        ("Sports", "Sports equipment and gear", None),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO categories (name, description, parent_id) VALUES (?, ?, ?)",
        categories,
    )

    subcategories = [
        ("Smartphones", "Mobile phones and accessories", 1),
        ("Laptops", "Laptop computers", 1),
        ("Men", "Men clothing", 2),
        ("Women", "Women clothing", 2),
        ("Fiction", "Fiction books", 3),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO categories (name, description, parent_id) VALUES (?, ?, ?)",
        subcategories,
    )

    # Users
    users = [
        ("alice@example.com", "alice_w", "Alice", "Williams", "$2b$12$hash1", "+1-555-0101", "New York", "US"),
        ("bob@example.com", "bob_j", "Bob", "Johnson", "$2b$12$hash2", "+1-555-0102", "Los Angeles", "US"),
        ("carol@example.com", "carol_s", "Carol", "Smith", "$2b$12$hash3", "+44-20-7946", "London", "UK"),
        ("dave@example.com", "dave_b", "Dave", "Brown", "$2b$12$hash4", "+1-555-0104", "Chicago", "US"),
        ("eve@example.com", "eve_d", "Eve", "Davis", "$2b$12$hash5", "+49-30-1234", "Berlin", "DE"),
        ("frank@example.com", "frank_m", "Frank", "Miller", "$2b$12$hash6", "+1-555-0106", "Houston", "US"),
        ("grace@example.com", "grace_w", "Grace", "Wilson", "$2b$12$hash7", "+1-555-0107", "Phoenix", "US"),
        ("henry@example.com", "henry_t", "Henry", "Taylor", "$2b$12$hash8", "+44-20-7947", "Manchester", "UK"),
        ("iris@example.com", "iris_a", "Iris", "Anderson", "$2b$12$hash9", "+1-555-0109", "San Diego", "US"),
        ("jack@example.com", "jack_t", "Jack", "Thomas", "$2b$12$hash10", "+1-555-0110", "Dallas", "US"),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO users (email, username, first_name, last_name, password_hash, phone, city, country) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        users,
    )

    # Products
    products = [
        ("iPhone 15 Pro", "Latest Apple smartphone", 999.99, 650.00, "IPHONE15P", 6, 150, 0.19),
        ("Samsung Galaxy S24", "Samsung flagship phone", 849.99, 550.00, "SGALS24", 6, 200, 0.17),
        ("MacBook Air M3", "Apple laptop with M3 chip", 1299.99, 900.00, "MBAIRM3", 7, 75, 1.24),
        ("Dell XPS 15", "Premium Windows laptop", 1199.99, 800.00, "DELLXPS15", 7, 60, 1.86),
        ("Classic T-Shirt", "Cotton crew neck tee", 29.99, 8.00, "TSH001M", 8, 500, 0.20),
        ("Running Shoes", "Lightweight running shoes", 89.99, 35.00, "RUNSH01", 10, 300, 0.65),
        ("Yoga Mat", "Non-slip exercise mat", 39.99, 12.00, "YOGAM01", 10, 400, 1.50),
        ("The Great Gatsby", "F. Scott Fitzgerald classic", 12.99, 3.00, "BOOK001", 10, 1000, 0.30),
        ("Garden Tool Set", "5-piece garden tool kit", 49.99, 18.00, "GARD001", 4, 150, 2.50),
        ("Wireless Earbuds", "Bluetooth 5.3 earbuds", 79.99, 25.00, "EARB001", 1, 350, 0.05),
        ("Smart Watch", "Fitness tracking smartwatch", 249.99, 100.00, "SWTCH01", 1, 200, 0.04),
        ("Denim Jacket", "Classic blue denim jacket", 69.99, 22.00, "DJKT001", 8, 180, 0.80),
        ("Python Cookbook", "Advanced Python recipes", 44.99, 15.00, "BOOK002", 3, 250, 0.60),
        ("LED Desk Lamp", "Adjustable LED desk lamp", 34.99, 10.00, "LAMP001", 4, 270, 1.20),
        ("Basketball", "Official size basketball", 29.99, 8.00, "BASK001", 10, 220, 0.62),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO products (name, description, price, cost, sku, category_id, stock_quantity, weight) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        products,
    )

    # Orders
    orders = [
        (1, "delivered", 1079.98, "New York", "US", "credit_card"),
        (2, "delivered", 849.99, "Los Angeles", "US", "paypal"),
        (3, "shipped", 1339.98, "London", "UK", "credit_card"),
        (4, "processing", 119.98, "Chicago", "US", "debit_card"),
        (5, "pending", 249.99, "Berlin", "DE", "credit_card"),
        (1, "delivered", 89.99, "New York", "US", "credit_card"),
        (6, "delivered", 1299.99, "Houston", "US", "credit_card"),
        (2, "shipped", 159.98, "Los Angeles", "US", "paypal"),
        (7, "delivered", 69.98, "Phoenix", "US", "debit_card"),
        (3, "cancelled", 29.99, "London", "UK", "credit_card"),
        (8, "delivered", 329.98, "Manchester", "UK", "credit_card"),
        (9, "processing", 79.99, "San Diego", "US", "paypal"),
        (10, "pending", 1199.99, "Dallas", "US", "credit_card"),
        (4, "delivered", 44.99, "Chicago", "US", "debit_card"),
        (5, "shipped", 169.98, "Berlin", "DE", "paypal"),
    ]
    cursor.executemany(
        "INSERT INTO orders (user_id, status, total_amount, shipping_city, shipping_country, payment_method) VALUES (?, ?, ?, ?, ?, ?)",
        orders,
    )

    # Order items
    order_items = [
        (1, 1, 1, 999.99, 999.99),
        (1, 10, 1, 79.99, 79.99),
        (2, 2, 1, 849.99, 849.99),
        (3, 3, 1, 1299.99, 1299.99),
        (3, 5, 1, 29.99, 29.99),
        (3, 14, 1, 34.99, 34.99),
        (4, 5, 2, 29.99, 59.98),
        (4, 7, 1, 39.99, 39.99),
        (4, 15, 1, 29.99, 29.99),
        (5, 11, 1, 249.99, 249.99),
        (6, 6, 1, 89.99, 89.99),
        (7, 3, 1, 1299.99, 1299.99),
        (8, 12, 1, 69.99, 69.99),
        (8, 6, 1, 89.99, 89.99),
        (9, 7, 1, 39.99, 39.99),
        (9, 15, 1, 29.99, 29.99),
        (10, 5, 1, 29.99, 29.99),
        (11, 11, 1, 249.99, 249.99),
        (11, 10, 1, 79.99, 79.99),
        (12, 10, 1, 79.99, 79.99),
        (13, 4, 1, 1199.99, 1199.99),
        (14, 13, 1, 44.99, 44.99),
        (15, 6, 1, 89.99, 89.99),
        (15, 10, 1, 79.99, 79.99),
    ]
    cursor.executemany(
        "INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) VALUES (?, ?, ?, ?, ?)",
        order_items,
    )

    # Reviews
    reviews = [
        (1, 1, 5, "Amazing phone", "Best iPhone yet, the camera is incredible.", 1),
        (2, 2, 4, "Great value", "Samsung delivers again, very happy with this.", 1),
        (3, 3, 5, "Perfect laptop", "M3 chip is blazing fast, love the battery life.", 1),
        (4, 5, 3, "Good basics", "Decent shirt, nothing special but comfortable.", 1),
        (5, 11, 4, "Nice watch", "Good fitness tracking, battery could be better.", 1),
        (6, 6, 5, "Best running shoes", "Super lightweight and comfortable for long runs.", 1),
        (7, 7, 4, "Solid mat", "Good grip, thick enough for comfort.", 0),
        (1, 10, 4, "Good sound", "Clear audio, comfortable fit, decent battery.", 1),
        (2, 12, 3, "Average jacket", "Looks good but the fit is a bit loose.", 0),
        (8, 11, 5, "Love it", "Tracks everything I need, sleek design.", 1),
        (9, 10, 5, "Excellent earbuds", "Best wireless earbuds I have owned.", 1),
        (10, 4, 4, "Powerful laptop", "Great for development, display is stunning.", 1),
        (3, 14, 4, "Good lamp", "Bright and adjustable, worth the price.", 0),
        (4, 13, 5, "Must read", "Excellent Python reference, well organized.", 1),
        (1, 6, 4, "Comfortable", "Great for daily runs, good cushioning.", 1),
    ]
    cursor.executemany(
        "INSERT OR IGNORE INTO reviews (user_id, product_id, rating, title, body, is_verified) VALUES (?, ?, ?, ?, ?, ?)",
        reviews,
    )

    conn.commit()


def main(db_path: str = "data/sample.db") -> None:
    """Create and seed the SQLite database."""
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(path))
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        create_schema(conn)
        seed_data(conn)
        print(f"Database created and seeded at: {path.resolve()}")

        cursor = conn.cursor()
        for table in ["categories", "users", "products", "orders", "order_items", "reviews"]:
            count = cursor.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table}: {count} rows")
    finally:
        conn.close()


if __name__ == "__main__":
    target = sys.argv[1] if len(sys.argv) > 1 else "data/sample.db"
    main(target)
