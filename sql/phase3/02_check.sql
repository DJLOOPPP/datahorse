USE olist_biz;
SELECT 'counts', 'customers', COUNT(*) FROM customers
UNION ALL SELECT 'counts','orders',COUNT(*) FROM orders
UNION ALL SELECT 'counts','order_items',COUNT(*) FROM order_items
UNION ALL SELECT 'counts','order_payments',COUNT(*) FROM order_payments
UNION ALL SELECT 'counts','order_reviews',COUNT(*) FROM order_reviews
UNION ALL SELECT 'counts','products',COUNT(*) FROM products
UNION ALL SELECT 'counts','sellers',COUNT(*) FROM sellers
UNION ALL SELECT 'counts','geolocation',COUNT(*) FROM geolocation
UNION ALL SELECT 'counts','product_category_name_translation',COUNT(*) FROM product_category_name_translation;
SELECT 'orphan',
 (SELECT COUNT(*) FROM orders o LEFT JOIN customers c USING(customer_id) WHERE c.customer_id IS NULL),
 (SELECT COUNT(*) FROM order_items i LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL),
 (SELECT COUNT(*) FROM order_items i LEFT JOIN products p USING(product_id) WHERE p.product_id IS NULL),
 (SELECT COUNT(*) FROM order_items i LEFT JOIN sellers s USING(seller_id) WHERE s.seller_id IS NULL),
 (SELECT COUNT(*) FROM order_payments p LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL),
 (SELECT COUNT(*) FROM order_reviews r LEFT JOIN orders o USING(order_id) WHERE o.order_id IS NULL);
SELECT 'audit',COUNT(*),SUM(i.order_id IS NULL),SUM(p.order_id IS NULL),
 SUM(i.due=p.paid),SUM(i.due<>p.paid),CAST(SUM(p.paid)*100 AS SIGNED)
FROM orders o
LEFT JOIN (SELECT order_id,SUM(price+freight_value) due FROM order_items GROUP BY order_id) i ON i.order_id=o.order_id
LEFT JOIN (SELECT order_id,SUM(payment_value) paid FROM order_payments GROUP BY order_id) p ON p.order_id=o.order_id;
SELECT 'sales',COALESCE(m,'ALL'),COUNT(*),CAST(SUM(goods)*100 AS SIGNED),CAST(SUM(freight)*100 AS SIGNED),
 SUM(item_count),COUNT(DISTINCT buyer),SUM(num_sellers>1),COUNT(on_time),SUM(on_time)
FROM (
 SELECT DATE_FORMAT(o.order_purchase_timestamp,'%Y-%m') m,c.customer_unique_id buyer,
 i.goods,i.freight,i.item_count,i.num_sellers,
 IF(o.order_delivered_customer_date>=o.order_purchase_timestamp,
 DATE(o.order_delivered_customer_date)<=DATE(o.order_estimated_delivery_date),NULL) on_time
 FROM orders o JOIN customers c ON o.customer_id=c.customer_id
 JOIN (SELECT order_id,SUM(price) goods,SUM(freight_value) freight,COUNT(*) item_count,
 COUNT(DISTINCT seller_id) num_sellers FROM order_items GROUP BY order_id) i ON i.order_id=o.order_id
 WHERE o.order_status='delivered' AND o.order_purchase_timestamp>='2017-01-01' AND o.order_purchase_timestamp<'2018-09-01'
) d GROUP BY m WITH ROLLUP;
