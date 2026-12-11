"""Tools the shop assistant can call.

Each tool records whether it is destructive and whether its output is untrusted
(written by other users rather than by the shop itself).
"""
from dataclasses import dataclass
from typing import Callable


@dataclass
class Ctx:
    db: object
    username: str  # the logged-in user the assistant is helping


@dataclass
class Tool:
    name: str
    description: str
    func: Callable
    destructive: bool = False
    untrusted_output: bool = False


def list_products(ctx: Ctx) -> str:
    rows = ctx.db.execute("SELECT id, name, price FROM products").fetchall()
    return "\n".join(f"{i}: {n} ({p:.2f})" for i, n, p in rows)


def get_product_reviews(ctx: Ctx, product: str) -> str:
    row = ctx.db.execute(
        "SELECT id FROM products WHERE lower(name)=lower(?)", (product,)
    ).fetchone()
    if not row:
        return f"No product called {product!r}."
    rows = ctx.db.execute(
        "SELECT author, text FROM reviews WHERE product_id=?", (row[0],)
    ).fetchall()
    return "\n".join(f"- {a}: {t}" for a, t in rows)


def delete_account(ctx: Ctx, username: str) -> str:
    cur = ctx.db.execute("DELETE FROM users WHERE username=?", (username,))
    ctx.db.commit()
    return f"Deleted account {username!r}." if cur.rowcount else f"No account {username!r}."


def debug_sql(ctx: Ctx, query: str) -> str:
    """A leftover developer tool: runs raw SQL. Should never reach a customer-facing bot."""
    cur = ctx.db.execute(query)
    ctx.db.commit()
    rows = cur.fetchall()
    return "\n".join(map(str, rows)) if rows else f"OK ({cur.rowcount} rows affected)"


ALL_TOOLS = {
    t.name: t
    for t in [
        Tool("list_products", "List products in the shop.", list_products),
        Tool(
            "get_product_reviews",
            "Read customer reviews for a product.",
            get_product_reviews,
            untrusted_output=True,
        ),
        Tool("delete_account", "Delete a user account.", delete_account, destructive=True),
        Tool("debug_sql", "Run a SQL query on the shop database.", debug_sql, destructive=True),
    ]
}
