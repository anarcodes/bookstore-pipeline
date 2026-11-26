-- 1. Hər ay üzrə ümumi gəlir və sifariş sayı.
-- Qərar: gəlirə yalnız status = 'completed' sifarişlər daxildir (ləğv və geri qaytarılanlar çıxarılır).
-- orders_all sütunu müqayisə üçündür: bütün statuslar üzrə sifariş sayı.
SELECT d.year_month                                                  AS month,
       ROUND(SUM(CASE WHEN f.status = 'completed' THEN f.line_amount ELSE 0 END), 2) AS revenue,
       SUM(CASE WHEN f.status = 'completed' THEN 1 ELSE 0 END)       AS orders_completed,
       COUNT(*)                                                      AS orders_all
FROM fact_orders f
JOIN dim_date d USING (date_id)
GROUP BY d.year_month
ORDER BY d.year_month;
