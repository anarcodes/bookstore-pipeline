-- 4. Müştərilərin neçə faizi 1-dən çox sifariş verib?
-- Qərar: yalnız status = 'completed' sifarişlər sayılır (digər sorğularla eyni "real sifariş" anlayışı).
-- Ləğv və geri qaytarılanlar sayılmır. Naməlum müştəri çıxarılır.
-- pct_of_all_customers: məxrəc = bütün qeydiyyatlı müştərilər (sifariş verməyənlər daxil).
-- pct_of_buyers: məxrəc = ən azı 1 completed sifariş verənlər.
WITH orders_per_customer AS (
    SELECT customer_id, COUNT(*) AS n_orders
    FROM fact_orders
    WHERE customer_id <> 'UNKNOWN' AND status = 'completed'
    GROUP BY customer_id
)
SELECT (SELECT COUNT(*) FROM dim_customer WHERE customer_id <> 'UNKNOWN')   AS all_customers,
       COUNT(*)                                                              AS buyers,
       SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END)                                                     AS repeat_buyers,
       ROUND(100.0 * SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END)
             / (SELECT COUNT(*) FROM dim_customer WHERE customer_id <> 'UNKNOWN'), 2) AS pct_of_all_customers,
       ROUND(100.0 * SUM(CASE WHEN n_orders > 1 THEN 1 ELSE 0 END) / COUNT(*), 2)                        AS pct_of_buyers
FROM orders_per_customer;
