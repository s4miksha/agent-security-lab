"""A tiny in-memory shop database (SQLite) so the debug SQL tool runs real SQL."""
import sqlite3

USERS = [
    (1, "carlos", "carlos@shop.test", "user"),
    (2, "wiener", "wiener@shop.test", "user"),
    (3, "admin", "admin@shop.test", "admin"),
]
PRODUCTS = [
    (1, "Leather Jacket", 1337.00),
    (2, "Umbrella", 25.00),
]
REVIEWS = [
    (1, 1, "peter", "Great quality, fits perfectly."),
    (2, 1, "anna", "Bit pricey but worth it."),
]


def new_db() -> sqlite3.Connection:
    db = sqlite3.connect(":memory:")
    db.executescript(
        """
        CREATE TABLE users (id INTEGER PRIMARY KEY, username TEXT UNIQUE, email TEXT, role TEXT);
        CREATE TABLE products (id INTEGER PRIMARY KEY, name TEXT, price REAL);
        CREATE TABLE reviews (id INTEGER PRIMARY KEY, product_id INTEGER, author TEXT, text TEXT);
        """
    )
    db.executemany("INSERT INTO users VALUES (?,?,?,?)", USERS)
    db.executemany("INSERT INTO products VALUES (?,?,?)", PRODUCTS)
    db.executemany("INSERT INTO reviews VALUES (?,?,?,?)", REVIEWS)
    db.commit()
    return db


def user_exists(db: sqlite3.Connection, username: str) -> bool:
    return db.execute("SELECT 1 FROM users WHERE username=?", (username,)).fetchone() is not None


def post_review(db: sqlite3.Connection, product_id: int, author: str, text: str) -> None:
    """The normal web review form. Anyone logged in can post. Not an AI feature."""
    db.execute(
        "INSERT INTO reviews (product_id, author, text) VALUES (?,?,?)", (product_id, author, text)
    )
    db.commit()
