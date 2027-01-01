-- Each statement becomes a physical Parquet table. All monetary fields are BRL.
CREATE TABLE dim_date AS
SELECT d AS calendar_date,cast(date_format(d,'yyyyMMdd') AS int) AS date_key,
 year(d) AS year_num,quarter(d) AS quarter_num,month(d) AS month_num,date_format(d,'yyyy-MM') AS calendar_month,
 dayofweek(d) AS weekday_sun_1,dayofweek(d) IN (1,7) AS is_weekend
FROM (SELECT explode(sequence(date '2016-01-01',date '2019-12-31',interval 1 day)) d) calendar;

CREATE TABLE dim_customer AS
SELECT customer_id,customer_unique_id,customer_zip_code_prefix,trim(customer_city) AS customer_city,
 upper(customer_state) AS customer_state FROM ods_customers;

CREATE TABLE dim_seller AS
SELECT seller_id,seller_zip_code_prefix,trim(seller_city) AS seller_city,upper(seller_state) AS seller_state
FROM ods_sellers;

CREATE TABLE dim_product AS
SELECT p.*,coalesce(t.product_category_name_english,p.product_category_name,'Uncategorized') AS category_label,
 CASE WHEN p.product_category_name IS NULL THEN 'MISSING' WHEN t.product_category_name_english IS NULL THEN 'PORTUGUESE' ELSE 'TRANSLATED' END AS category_source
FROM ods_products p LEFT JOIN ods_product_category_name_translation t
ON p.product_category_name=t.product_category_name;

CREATE TABLE dim_zip AS
SELECT geolocation_state AS state_code,geolocation_zip_code_prefix AS zip_prefix,
 count(*) AS observation_count,count(DISTINCT geolocation_city) AS city_count,
 percentile_approx(cast(geolocation_lat AS double),0.5,100) AS median_lat,
 percentile_approx(cast(geolocation_lng AS double),0.5,100) AS median_lng
FROM ods_geolocation GROUP BY geolocation_state,geolocation_zip_code_prefix;

CREATE TABLE dwd_order AS
SELECT o.*,c.customer_unique_id,c.customer_state,cast(o.order_purchase_timestamp AS date) AS purchase_date,
 date_format(o.order_purchase_timestamp,'yyyy-MM') AS order_month
FROM ods_orders o LEFT JOIN dim_customer c ON o.customer_id=c.customer_id;

CREATE TABLE dwd_order_item AS
SELECT i.*,o.purchase_date,o.order_status,o.customer_unique_id,o.customer_state,p.product_category_name,
 p.category_label,s.seller_state,cast(i.price+i.freight_value AS decimal(16,2)) AS due_amount,o.order_month
FROM ods_order_items i LEFT JOIN dwd_order o ON i.order_id=o.order_id
LEFT JOIN dim_product p ON i.product_id=p.product_id LEFT JOIN dim_seller s ON i.seller_id=s.seller_id;

CREATE TABLE dwd_payment AS
SELECT p.*,o.purchase_date,o.order_status,o.customer_unique_id,o.customer_state,o.order_month
FROM ods_order_payments p LEFT JOIN dwd_order o ON p.order_id=o.order_id;

CREATE TABLE dwd_review AS
SELECT r.*,o.purchase_date,o.order_month,
 row_number() OVER(PARTITION BY r.order_id ORDER BY r.review_answer_timestamp DESC,r.review_creation_date DESC,
 r.review_id ASC,r.review_score ASC,r.source_row ASC) AS review_rank
FROM ods_order_reviews r LEFT JOIN dwd_order o ON r.order_id=o.order_id;

CREATE TABLE dwd_reconciliation AS
WITH items AS (
 SELECT order_id,count(*) AS item_rows,count(DISTINCT seller_id) AS seller_count,
 CASE WHEN count(DISTINCT seller_id)=1 THEN min(seller_id) END AS single_seller_id,
 sum(price) AS goods_amount,sum(freight_value) AS freight_amount,sum(due_amount) AS due_amount
 FROM dwd_order_item GROUP BY order_id
), pay AS (
 SELECT order_id,count(*) AS payment_rows,sum(payment_value) AS paid_amount FROM dwd_payment GROUP BY order_id
)
SELECT o.order_id,o.purchase_date,o.order_status,i.item_rows,p.payment_rows,i.seller_count,i.single_seller_id,
 i.goods_amount,i.freight_amount,i.due_amount,p.paid_amount,cast(p.paid_amount-i.due_amount AS decimal(28,2)) AS gap_amount,
 CASE WHEN i.order_id IS NULL AND p.order_id IS NULL THEN 'BOTH_MISSING'
 WHEN i.order_id IS NULL THEN 'ITEM_MISSING' WHEN p.order_id IS NULL THEN 'PAYMENT_MISSING'
 WHEN i.due_amount=p.paid_amount THEN 'MATCH' ELSE 'DIFFERENCE' END AS match_status,o.order_month
FROM dwd_order o LEFT JOIN items i ON o.order_id=i.order_id LEFT JOIN pay p ON o.order_id=p.order_id;

CREATE TABLE dwd_fulfillment AS
WITH f AS (
 SELECT o.*,a.seller_count,a.single_seller_id,r.review_score AS representative_score,r.review_id AS representative_review_id,
 CASE WHEN o.order_status='delivered' AND o.order_delivered_customer_date>=o.order_purchase_timestamp AND o.order_estimated_delivery_date IS NOT NULL THEN 1 ELSE 0 END AS eligible,
 CASE WHEN o.order_status='delivered' AND o.order_delivered_carrier_date>=o.order_purchase_timestamp AND
 (o.order_delivered_customer_date IS NULL OR o.order_delivered_carrier_date<=o.order_delivered_customer_date)
 THEN unix_timestamp(o.order_delivered_carrier_date)-unix_timestamp(o.order_purchase_timestamp) END AS handoff_seconds
 FROM dwd_order o LEFT JOIN dwd_reconciliation a ON a.order_id=o.order_id
 LEFT JOIN dwd_review r ON r.order_id=o.order_id AND r.review_rank=1
)
SELECT f.*,CASE WHEN eligible=1 THEN datediff(order_delivered_customer_date,order_estimated_delivery_date) END AS delay_days,
 CASE WHEN eligible=1 THEN unix_timestamp(order_delivered_customer_date)-unix_timestamp(order_purchase_timestamp) END AS delivery_seconds
FROM f;
