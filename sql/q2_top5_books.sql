-- 2. Gəlirə görə ən çox satan 5 kitab (yalnız completed).
SELECT p.product_id, p.title, p.category,
       ROUND(SUM(f.line_amount), 2) AS revenue,
       SUM(f.quantity)              AS units_sold
FROM fact_orders f
JOIN dim_product p USING (product_id)
WHERE f.status = 'completed'
GROUP BY p.product_id, p.title, p.category
ORDER BY revenue DESC, p.product_id
LIMIT 5;
