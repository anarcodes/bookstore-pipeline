"""Yükləmədən sonra işləyən məlumat keyfiyyəti yoxlamaları.
Hər yoxlama "pis sətir sayı" qaytaran sorğudur: 0 olmalıdır.
ERROR olanlar pipeline-ı dayandırır (çıxış kodu 1), WARN olanlar yalnız xəbərdarlıq edir."""

CHECKS = [
    # (ad, ciddilik, pis sətirləri sayan SQL)
    ("fakt: mənfi/sıfır miqdar", "ERROR",
     "SELECT COUNT(*) FROM fact_orders WHERE quantity <= 0"),
    ("fakt: naməlum məhsul (dim_product-da yoxdur)", "ERROR",
     """SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_product p USING (product_id) WHERE p.product_id IS NULL"""),
    ("fakt: naməlum müştəri (dim_customer-də yoxdur)", "ERROR",
     """SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_customer c USING (customer_id) WHERE c.customer_id IS NULL"""),
    ("fakt: dim_date-də olmayan tarix", "ERROR",
     """SELECT COUNT(*) FROM fact_orders f
        LEFT JOIN dim_date d USING (date_id) WHERE d.date_id IS NULL"""),
    ("fakt: date_id sifariş tarixi ilə uyğun deyil", "ERROR",
     """SELECT COUNT(*) FROM fact_orders f JOIN dim_date d USING (date_id)
        WHERE d.full_date <> substr(f.order_ts, 1, 10)"""),
    ("fakt: line_amount != quantity * unit_price", "ERROR",
     "SELECT COUNT(*) FROM fact_orders WHERE ABS(line_amount - quantity * unit_price) > 0.005"),
    ("fakt: icazə verilməyən status", "ERROR",
     "SELECT COUNT(*) FROM fact_orders WHERE status NOT IN ('completed','cancelled','refunded')"),
    ("dim_customer: təkrarlanan e-poçt", "ERROR",
     """SELECT COUNT(*) FROM (SELECT email FROM dim_customer WHERE email IS NOT NULL
                              GROUP BY email HAVING COUNT(*) > 1)"""),
    ("dim_product: kateqoriyası boş", "ERROR",
     "SELECT COUNT(*) FROM dim_product WHERE category IS NULL OR category = ''"),
    ("dim_product: qiymət hələ də boşdur", "WARN",
     "SELECT COUNT(*) FROM dim_product WHERE price IS NULL"),
    ("fakt: müştərisi naməlum olan sifarişlər (UNKNOWN)", "WARN",
     "SELECT COUNT(*) FROM fact_orders WHERE customer_id = 'UNKNOWN'"),
    ("fakt: sifariş qeydiyyatdan əvvəl verilib", "WARN",
     """SELECT COUNT(*) FROM fact_orders f JOIN dim_customer c USING (customer_id)
        WHERE c.signup_date IS NOT NULL AND substr(f.order_ts, 1, 10) < c.signup_date"""),
    ("rejected_orders: karantindəki sətirlər", "WARN",
     "SELECT COUNT(*) FROM rejected_orders"),
]


def run_checks(conn):
    """Nəticələri çap edir. ERROR səviyyəsində uğursuzluq varsa False qaytarır."""
    ok = True
    print("\nMəlumat keyfiyyəti yoxlamaları:")
    for name, severity, sql in CHECKS:
        bad = conn.execute(sql).fetchone()[0]
        if bad == 0:
            status = "PASS"
        elif severity == "ERROR":
            status, ok = "FAIL", False
        else:
            status = "WARN"
        print(f"  [{status}] {name}: {bad}")
    return ok
