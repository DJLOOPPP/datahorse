SELECT 'sales',coalesce(f.order_month,'ALL'),count(*),cast(sum(a.goods_amount)*100 AS bigint),cast(sum(a.freight_amount)*100 AS bigint),sum(a.item_rows),count(distinct f.customer_unique_id),sum(if(f.seller_count>1,1,0)),sum(f.eligible),sum(if(f.delay_days<=0,1,0))
FROM dwd_fulfillment f JOIN dwd_reconciliation a ON f.order_id=a.order_id
WHERE f.order_status='delivered' AND f.order_month BETWEEN '2017-01' AND '2018-08'
GROUP BY ROLLUP(f.order_month);

SELECT 'audit',count(*),sum(if(item_rows IS NULL,1,0)),sum(if(payment_rows IS NULL,1,0)),sum(if(match_status='MATCH',1,0)),sum(if(match_status='DIFFERENCE',1,0)),cast(sum(paid_amount)*100 AS bigint)
FROM dwd_reconciliation;

SELECT 'orders',order_id,item_rows,cast(due_amount*100 AS bigint),payment_rows,cast(paid_amount*100 AS bigint)
FROM dwd_reconciliation WHERE match_status<>'MATCH' OR (item_rows>1 AND payment_rows>1);

SELECT 'quality',count(DISTINCT order_id),count(representative_score),sum(if(seller_count>1,1,0)),sum(eligible),sum(if(delay_days<=0,1,0)),count(DISTINCT customer_unique_id)
FROM dwd_fulfillment WHERE order_status='delivered';

SELECT 'review',case when delay_days<=0 then 0 when delay_days<=3 then 1 when delay_days<=7 then 2 else 3 end AS bucket,count(*),count(representative_score),round(avg(representative_score),4)
FROM dwd_fulfillment WHERE eligible=1 AND order_month BETWEEN '2017-01' AND '2018-08'
GROUP BY case when delay_days<=0 then 0 when delay_days<=3 then 1 when delay_days<=7 then 2 else 3 end;

SELECT 'geo',sum(observation_count),count(*),count(distinct state_code,zip_prefix) FROM dim_zip;
SELECT 'keys',count(distinct order_id,order_item_id),count(category_label),count(seller_state),count(customer_unique_id) FROM dwd_order_item;
SELECT 'keys_pay',count(distinct order_id,payment_sequential),count(customer_unique_id) FROM dwd_payment;
SELECT 'keys_review',count(distinct source_row),count(distinct order_id),sum(if(review_rank=1,1,0)),count(review_comment_message) FROM dwd_review;
SELECT 'keys_order',count(distinct order_id),count(customer_unique_id),count(distinct customer_unique_id) FROM dwd_order;
SELECT 'totals',cast(sum(price)*100 AS bigint),cast(sum(freight_value)*100 AS bigint),count(*) FROM dwd_order_item WHERE order_status='delivered';
SELECT 'nulls.customers',count(*)-count(customer_id),count(*)-count(customer_unique_id),count(*)-count(customer_zip_code_prefix),count(*)-count(customer_city),count(*)-count(customer_state) FROM ods_customers;
SELECT 'nulls.orders',count(*)-count(order_id),count(*)-count(customer_id),count(*)-count(order_status),count(*)-count(order_purchase_timestamp),count(*)-count(order_approved_at),count(*)-count(order_delivered_carrier_date),count(*)-count(order_delivered_customer_date),count(*)-count(order_estimated_delivery_date) FROM ods_orders;
SELECT 'nulls.order_items',count(*)-count(order_id),count(*)-count(order_item_id),count(*)-count(product_id),count(*)-count(seller_id),count(*)-count(shipping_limit_date),count(*)-count(price),count(*)-count(freight_value) FROM ods_order_items;
SELECT 'nulls.order_payments',count(*)-count(order_id),count(*)-count(payment_sequential),count(*)-count(payment_type),count(*)-count(payment_installments),count(*)-count(payment_value) FROM ods_order_payments;
SELECT 'nulls.order_reviews',count(*)-count(source_row),count(*)-count(review_id),count(*)-count(order_id),count(*)-count(review_score),count(*)-count(review_comment_title),count(*)-count(review_comment_message),count(*)-count(review_creation_date),count(*)-count(review_answer_timestamp) FROM ods_order_reviews;
SELECT 'nulls.sellers',count(*)-count(seller_id),count(*)-count(seller_zip_code_prefix),count(*)-count(seller_city),count(*)-count(seller_state) FROM ods_sellers;
SELECT 'nulls.products',count(*)-count(product_id),count(*)-count(product_category_name),count(*)-count(product_name_lenght),count(*)-count(product_description_lenght),count(*)-count(product_photos_qty),count(*)-count(product_weight_g),count(*)-count(product_length_cm),count(*)-count(product_height_cm),count(*)-count(product_width_cm) FROM ods_products;
SELECT 'nulls.product_category_name_translation',count(*)-count(product_category_name),count(*)-count(product_category_name_english) FROM ods_product_category_name_translation;
SELECT 'nulls.geolocation',count(*)-count(source_row),count(*)-count(geolocation_zip_code_prefix),count(*)-count(geolocation_lat),count(*)-count(geolocation_lng),count(*)-count(geolocation_city),count(*)-count(geolocation_state) FROM ods_geolocation;
