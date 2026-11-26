-- 5. Hər kateqoriyada gəlirə görə 1-ci yerdə olan kitab (window function: RANK).
-- RANK: bərabər gəlirdə hər iki kitab 1-ci sayılır (bərabərlik gizlədilmir).
WITH book_revenue AS (
    SELECT p.category, p.product_id, p.title,
           ROUND(SUM(f.line_amount), 2) AS revenue
    FROM fact_orders f
    JOIN dim_product p USING (product_id)
    WHERE f.status = 'completed'
    GROUP BY p.category, p.product_id, p.title
),
ranked AS (
    SELECT *, RANK() OVER (PARTITION BY category ORDER BY revenue DESC) AS rnk
    FROM book_revenue
)
SELECT category, product_id, title, revenue
FROM ranked
WHERE rnk = 1
ORDER BY category, product_id;
