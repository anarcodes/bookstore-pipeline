-- 3. Hər şəhər üzrə gəlir və müştəri sayı.
-- customers = şəhərdə qeydiyyatlı müştərilər, buyers = ən azı 1 completed sifariş verənlər.
-- 'Naməlum' sətri: müştərisi göstərilməyən sifarişlərin gəliridir (müştəri sayı 0).
SELECT c.city,
       COUNT(DISTINCT CASE WHEN c.customer_id <> 'UNKNOWN' THEN c.customer_id END) AS customers,
       COUNT(DISTINCT f.customer_id)                                  AS buyers,
       ROUND(COALESCE(SUM(f.line_amount), 0), 2)                      AS revenue
FROM dim_customer c
LEFT JOIN fact_orders f
       ON f.customer_id = c.customer_id AND f.status = 'completed'
GROUP BY c.city
ORDER BY revenue DESC;
