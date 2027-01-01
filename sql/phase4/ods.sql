CREATE TABLE ods_customers AS SELECT
  customer_id AS customer_id,
  customer_unique_id AS customer_unique_id,
  customer_zip_code_prefix AS customer_zip_code_prefix,
  decode(unhex(customer_city),'UTF-8') AS customer_city,
  customer_state AS customer_state
FROM raw_customers;

CREATE TABLE ods_orders AS SELECT
  order_id AS order_id,
  customer_id AS customer_id,
  decode(unhex(order_status),'UTF-8') AS order_status,
  cast(order_purchase_timestamp AS timestamp) AS order_purchase_timestamp,
  cast(order_approved_at AS timestamp) AS order_approved_at,
  cast(order_delivered_carrier_date AS timestamp) AS order_delivered_carrier_date,
  cast(order_delivered_customer_date AS timestamp) AS order_delivered_customer_date,
  cast(order_estimated_delivery_date AS timestamp) AS order_estimated_delivery_date
FROM raw_orders;

CREATE TABLE ods_order_items AS SELECT
  order_id AS order_id,
  cast(order_item_id AS int) AS order_item_id,
  product_id AS product_id,
  seller_id AS seller_id,
  cast(shipping_limit_date AS timestamp) AS shipping_limit_date,
  cast(price AS DECIMAL(14,2)) AS price,
  cast(freight_value AS DECIMAL(14,2)) AS freight_value
FROM raw_order_items;

CREATE TABLE ods_order_payments AS SELECT
  order_id AS order_id,
  cast(payment_sequential AS int) AS payment_sequential,
  decode(unhex(payment_type),'UTF-8') AS payment_type,
  cast(payment_installments AS int) AS payment_installments,
  cast(payment_value AS DECIMAL(14,2)) AS payment_value
FROM raw_order_payments;

CREATE TABLE ods_order_reviews AS SELECT
  cast(source_row AS int) AS source_row,
  review_id AS review_id,
  order_id AS order_id,
  cast(review_score AS int) AS review_score,
  decode(unhex(review_comment_title),'UTF-8') AS review_comment_title,
  decode(unhex(review_comment_message),'UTF-8') AS review_comment_message,
  cast(review_creation_date AS timestamp) AS review_creation_date,
  cast(review_answer_timestamp AS timestamp) AS review_answer_timestamp
FROM raw_order_reviews;

CREATE TABLE ods_sellers AS SELECT
  seller_id AS seller_id,
  seller_zip_code_prefix AS seller_zip_code_prefix,
  decode(unhex(seller_city),'UTF-8') AS seller_city,
  seller_state AS seller_state
FROM raw_sellers;

CREATE TABLE ods_products AS SELECT
  product_id AS product_id,
  decode(unhex(product_category_name),'UTF-8') AS product_category_name,
  cast(product_name_lenght AS int) AS product_name_lenght,
  cast(product_description_lenght AS int) AS product_description_lenght,
  cast(product_photos_qty AS int) AS product_photos_qty,
  cast(product_weight_g AS int) AS product_weight_g,
  cast(product_length_cm AS int) AS product_length_cm,
  cast(product_height_cm AS int) AS product_height_cm,
  cast(product_width_cm AS int) AS product_width_cm
FROM raw_products;

CREATE TABLE ods_product_category_name_translation AS SELECT
  decode(unhex(product_category_name),'UTF-8') AS product_category_name,
  decode(unhex(product_category_name_english),'UTF-8') AS product_category_name_english
FROM raw_product_category_name_translation;

CREATE TABLE ods_geolocation AS SELECT
  cast(source_row AS int) AS source_row,
  geolocation_zip_code_prefix AS geolocation_zip_code_prefix,
  cast(geolocation_lat AS DECIMAL(24,20)) AS geolocation_lat,
  cast(geolocation_lng AS DECIMAL(24,20)) AS geolocation_lng,
  decode(unhex(geolocation_city),'UTF-8') AS geolocation_city,
  geolocation_state AS geolocation_state
FROM raw_geolocation;
