"""Pipeline-ın giriş nöqtəsi.

    python -m pipeline.run                                   # əsas yükləmə
    python -m pipeline.run --orders data/orders_2026_11_01.csv   # inkremental yükləmə
"""
import argparse
import sys
from pathlib import Path

from . import clean, load, quality

DEFAULT_ORDERS = ["orders_2026_08_10.csv"]


def print_stats(title, stats):
    print(f"\n{title}")
    for key, value in stats.items():
        print(f"  {key}: {value}")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Kitab mağazası data pipeline")
    ap.add_argument("--data-dir", default="data")
    ap.add_argument("--db", default="db/bookstore.db")
    ap.add_argument("--orders", nargs="+",
                    help="Sifariş CSV faylları (verilməsə: orders_2026_08_10.csv)")
    args = ap.parse_args(argv)

    data_dir = Path(args.data_dir)
    order_files = [Path(p) for p in args.orders] if args.orders \
        else [data_dir / f for f in DEFAULT_ORDERS]

    customers, c_stats = clean.clean_customers(clean.read_csv(data_dir / "customers.csv"))
    products, p_stats = clean.clean_products(clean.read_csv(data_dir / "products.csv"))
    print_stats("customers.csv", c_stats)
    print_stats("products.csv", p_stats)

    known_products = {p["product_id"] for p in products}
    known_customers = {c["customer_id"] for c in customers}

    conn = load.connect(args.db)
    try:
        with conn:  # tək tranzaksiya: ya hamısı yazılır, ya heç nə
            load.upsert_customers(conn, customers)
            load.upsert_products(conn, products)
            for path in order_files:
                good, rejected, o_stats = clean.clean_orders(
                    clean.read_csv(path), known_products, known_customers)
                print_stats(path.name, o_stats)
                load.upsert_orders(conn, good, rejected, path.name)
            filled = load.backfill_missing_catalog_prices(conn)
            print(f"\nKataloq qiyməti sifarişlərdən bərpa edilən kitab sayı: {filled}")

        for table in ("dim_customer", "dim_product", "dim_date", "fact_orders", "rejected_orders"):
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            print(f"  {table}: {n} sətir")

        ok = quality.run_checks(conn)
    finally:
        conn.close()
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
