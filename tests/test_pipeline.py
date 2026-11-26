"""İşə salmaq:  python -m unittest discover -s tests -v"""
import sqlite3
import tempfile
import unittest
from pathlib import Path

from pipeline import clean, run

DATA = Path(__file__).resolve().parent.parent / "data"


def snapshot(db):
    conn = sqlite3.connect(db)
    out = {t: conn.execute(f"SELECT * FROM {t} ORDER BY 1,2").fetchall()
           for t in ("dim_customer", "dim_product", "dim_date", "fact_orders", "rejected_orders")}
    conn.close()
    return out


class CleanRules(unittest.TestCase):
    def test_fold_azeri(self):
        self.assertEqual(clean.fold("BƏDİİ"), "bedii")
        self.assertEqual(clean.fold(" Uşaq kitabları "), "usaq kitablari")

    def test_dates_and_timestamps(self):
        self.assertEqual(clean.parse_date("31.12.2024"), "2024-12-31")
        self.assertEqual(clean.parse_date("12/01/2024"), "2024-01-12")  # gün/ay/il
        self.assertEqual(clean.parse_ts("05.10.2026 22:15"), "2026-10-05 22:15:00")
        self.assertEqual(clean.parse_ts("2026-10-28T03:29:40"), "2026-10-28 03:29:40")

    def test_prices(self):
        self.assertEqual(clean.parse_price("22 AZN"), 22.0)
        self.assertEqual(clean.parse_price("25,00"), 25.0)
        self.assertIsNone(clean.parse_price(""))

    def test_order_rules(self):
        base = {"order_id": "O1", "order_ts": "2026-08-01 10:00:00", "customer_id": "C1",
                "product_id": "P1", "quantity": "1", "unit_price": "10.00", "status": "COMPLETED"}
        rows = [base, dict(base),                                  # dəqiq dublikat
                {**base, "order_id": "O2", "quantity": "-1"},      # mənfi miqdar
                {**base, "order_id": "O3", "product_id": "P999"},  # naməlum məhsul
                {**base, "order_id": "O4", "customer_id": ""}]     # boş müştəri
        good, rejected, stats = clean.clean_orders(rows, {"P1"}, {"C1"})
        self.assertEqual([o["order_id"] for o in good], ["O1", "O4"])
        self.assertEqual(good[0]["status"], "completed")
        self.assertEqual(good[1]["customer_id"], clean.UNKNOWN_CUSTOMER_ID)
        self.assertEqual({r["reason"] for r in rejected},
                         {"non_positive_quantity", "unknown_product"})
        self.assertEqual(stats["exact_duplicate_dropped"], 1)


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = str(Path(self.tmp.name) / "t.db")
        self.addCleanup(self.tmp.cleanup)

    def _run(self, *orders):
        args = ["--data-dir", str(DATA), "--db", self.db]
        if orders:
            args += ["--orders", *[str(DATA / o) for o in orders]]
        return run.main(args)

    def test_idempotent(self):
        self.assertEqual(self._run(), 0)
        first = snapshot(self.db)
        self.assertEqual(self._run(), 0)
        self.assertEqual(first, snapshot(self.db))

    def test_incremental_updates_status_without_duplicates(self):
        self._run()
        conn = sqlite3.connect(self.db)
        before = conn.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
        self.assertEqual(conn.execute(
            "SELECT status FROM fact_orders WHERE order_id='O000610'").fetchone()[0], "completed")
        conn.close()

        self._run("orders_2026_11_01.csv")
        conn = sqlite3.connect(self.db)
        after = conn.execute("SELECT COUNT(*) FROM fact_orders").fetchone()[0]
        self.assertEqual(conn.execute(
            "SELECT status FROM fact_orders WHERE order_id='O000610'").fetchone()[0], "refunded")
        conn.close()
        self.assertEqual(after - before, 60)          # 68 sətir - 8 yenilənən sifariş
        first = snapshot(self.db)
        self._run("orders_2026_11_01.csv")            # təkrar -> dəyişiklik yoxdur
        self.assertEqual(first, snapshot(self.db))


if __name__ == "__main__":
    unittest.main()
