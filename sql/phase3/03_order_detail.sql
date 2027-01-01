-- Every exceptional or many-to-many order must match the raw Python baseline.
SELECT o.order_id,i.n,CAST(i.due*100 AS SIGNED),p.n,CAST(p.paid*100 AS SIGNED)
FROM orders o
LEFT JOIN (SELECT order_id,COUNT(*) n,SUM(price+freight_value) due FROM order_items GROUP BY order_id) i ON i.order_id=o.order_id
LEFT JOIN (SELECT order_id,COUNT(*) n,SUM(payment_value) paid FROM order_payments GROUP BY order_id) p ON p.order_id=o.order_id
WHERE i.n IS NULL OR p.n IS NULL OR i.due<>p.paid OR (i.n>1 AND p.n>1);
