"""Təmiz sətirləri SQLite-a yükləyir. Bütün yazmalar UPSERT-dir
(INSERT ... ON CONFLICT DO UPDATE), ona görə skript neçə dəfə işə salınsa da
nəticə eyni qalır və yeni fayldakı dəyişmiş sifarişlər köhnənin üstünə yazılır."""
import sqlite3
from datetime import date
from pathlib import Path

from .clean import UNKNOWN_CUSTOMER_ID

SCHEMA_PATH = Path(__file__).resolve().parent.parent / "sql" / "schema.sql"


def connect(db_path):
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
    return conn


def upsert_customers(conn, rows):
    conn.executemany(
        """INSERT INTO dim_customer (customer_id, full_name, city, signup_date, email)
           VALUES (:customer_id, :full_name, :city, :signup_date, :email)
           ON CONFLICT(customer_id) DO UPDATE SET
               full_name=excluded.full_name, city=excluded.city,
               signup_date=excluded.signup_date, email=excluded.email""",
        rows,
    )
    # "Naməlum müştəri" üzvü: müştərisi boş olan sifarişlər itmir, bu sətrə bağlanır.
    conn.execute(
        """INSERT OR IGNORE INTO dim_customer (customer_id, full_name, city)
           VALUES (?, 'Naməlum müştəri', 'Naməlum')""",
        (UNKNOWN_CUSTOMER_ID,),
    )


def upsert_products(conn, rows):
    conn.executemany(
        """INSERT INTO dim_product (product_id, title, category, price)
           VALUES (:product_id, :title, :category, :price)
           ON CONFLICT(product_id) DO UPDATE SET
               title=excluded.title, category=excluded.category, price=excluded.price""",
        rows,
    )


def _upsert_dates(conn, orders):
    days = {o["order_ts"][:10] for o in orders}
    conn.executemany(
        """INSERT OR IGNORE INTO dim_date (date_id, full_date, year, month, year_month)
           VALUES (?, ?, ?, ?, ?)""",
        [
            (int(d.replace("-", "")), d, date.fromisoformat(d).year,
             date.fromisoformat(d).month, d[:7])
            for d in sorted(days)
        ],
    )


def upsert_orders(conn, orders, rejected, source_file):
    _upsert_dates(conn, orders)
    conn.executemany(
        """INSERT INTO fact_orders
               (order_id, order_ts, date_id, customer_id, product_id,
                quantity, unit_price, line_amount, status, source_file)
           VALUES (:order_id, :order_ts, :date_id, :customer_id, :product_id,
                   :quantity, :unit_price, :line_amount, :status, :source_file)
           ON CONFLICT(order_id) DO UPDATE SET
               order_ts=excluded.order_ts, date_id=excluded.date_id,
               customer_id=excluded.customer_id, product_id=excluded.product_id,
               quantity=excluded.quantity, unit_price=excluded.unit_price,
               line_amount=excluded.line_amount, status=excluded.status,
               source_file=excluded.source_file""",
        [
            {**o, "date_id": int(o["order_ts"][:10].replace("-", "")),
             "source_file": source_file}
            for o in orders
        ],
    )

    # Karantin: həmin faylın əvvəlki nəticəsi silinir, yenidən yazılır (təkrar işə salmaq təhlükəsizdir).
    conn.execute("DELETE FROM rejected_orders WHERE source_file = ?", (source_file,))
    conn.executemany(
        """INSERT INTO rejected_orders
               (source_file, order_id, reason, order_ts, customer_id, product_id,
                quantity, unit_price, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        [
            (source_file, r["raw"]["order_id"], r["reason"], r["raw"]["order_ts"],
             r["raw"]["customer_id"], r["raw"]["product_id"], r["raw"]["quantity"],
             r["raw"]["unit_price"], r["raw"]["status"])
            for r in rejected
        ],
    )


def backfill_missing_catalog_prices(conn):
    """Kataloqda qiyməti boş olan kitab üçün: bütün sifarişlərdə qiymət eynidirsə, onu götür."""
    cur = conn.execute(
        """UPDATE dim_product
              SET price = (SELECT MIN(unit_price) FROM fact_orders f
                            WHERE f.product_id = dim_product.product_id)
            WHERE price IS NULL
              AND (SELECT COUNT(DISTINCT unit_price) FROM fact_orders f
                    WHERE f.product_id = dim_product.product_id) = 1"""
    )
    return cur.rowcount
