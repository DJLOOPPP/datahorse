-- MySQL 5.7 / 8.0. Fail if the target database already exists.
CREATE DATABASE olist_biz CHARACTER SET utf8mb4 COLLATE utf8mb4_bin;
USE olist_biz;
CREATE TABLE customers (
 customer_id CHAR(32) PRIMARY KEY,
 customer_unique_id CHAR(32) NOT NULL,
 customer_zip_code_prefix CHAR(5) NOT NULL,
 customer_city VARCHAR(100) NOT NULL,
 customer_state CHAR(2) NOT NULL,
 KEY ix_buyer(customer_unique_id)
) ENGINE=InnoDB;
CREATE TABLE orders (
 order_id CHAR(32) PRIMARY KEY,
 customer_id CHAR(32) NOT NULL,
 order_status VARCHAR(32) NOT NULL,
 order_purchase_timestamp DATETIME NOT NULL,
 order_approved_at DATETIME,
 order_delivered_carrier_date DATETIME,
 order_delivered_customer_date DATETIME,
 order_estimated_delivery_date DATETIME NOT NULL,
 KEY ix_purchase(order_purchase_timestamp),
 KEY ix_customer(customer_id)
) ENGINE=InnoDB;
CREATE TABLE order_items (
 order_id CHAR(32) NOT NULL,
 order_item_id SMALLINT UNSIGNED NOT NULL,
 product_id CHAR(32) NOT NULL,
 seller_id CHAR(32) NOT NULL,
 shipping_limit_date DATETIME NOT NULL,
 price DECIMAL(14,2) NOT NULL,
 freight_value DECIMAL(14,2) NOT NULL,
 PRIMARY KEY(order_id,order_item_id),
 KEY ix_product(product_id),KEY ix_seller(seller_id)
) ENGINE=InnoDB;
CREATE TABLE order_payments (
 order_id CHAR(32) NOT NULL,
 payment_sequential SMALLINT UNSIGNED NOT NULL,
 payment_type VARCHAR(32) NOT NULL,
 payment_installments SMALLINT UNSIGNED NOT NULL,
 payment_value DECIMAL(14,2) NOT NULL,
 PRIMARY KEY(order_id,payment_sequential)
) ENGINE=InnoDB;
CREATE TABLE order_reviews (
 source_row INT UNSIGNED NOT NULL PRIMARY KEY,
 review_id CHAR(32) NOT NULL,
 order_id CHAR(32) NOT NULL,
 review_score TINYINT UNSIGNED NOT NULL,
 review_comment_title VARCHAR(255),
 review_comment_message TEXT,
 review_creation_date DATETIME NOT NULL,
 review_answer_timestamp DATETIME NOT NULL,
 KEY ix_review_order(order_id),KEY ix_review_id(review_id)
) ENGINE=InnoDB;
CREATE TABLE sellers (
 seller_id CHAR(32) PRIMARY KEY,
 seller_zip_code_prefix CHAR(5) NOT NULL,
 seller_city VARCHAR(100) NOT NULL,
 seller_state CHAR(2) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE products (
 product_id CHAR(32) PRIMARY KEY,
 product_category_name VARCHAR(100),
 product_name_lenght INT UNSIGNED,
 product_description_lenght INT UNSIGNED,
 product_photos_qty INT UNSIGNED,
 product_weight_g INT UNSIGNED,
 product_length_cm INT UNSIGNED,
 product_height_cm INT UNSIGNED,
 product_width_cm INT UNSIGNED
) ENGINE=InnoDB;
CREATE TABLE product_category_name_translation (
 product_category_name VARCHAR(100) PRIMARY KEY,
 product_category_name_english VARCHAR(100) NOT NULL
) ENGINE=InnoDB;
CREATE TABLE geolocation (
 source_row INT UNSIGNED NOT NULL PRIMARY KEY,
 geolocation_zip_code_prefix CHAR(5) NOT NULL,
 geolocation_lat DECIMAL(24,20) NOT NULL,
 geolocation_lng DECIMAL(24,20) NOT NULL,
 geolocation_city VARCHAR(100) NOT NULL,
 geolocation_state CHAR(2) NOT NULL,
 KEY ix_zip(geolocation_zip_code_prefix,geolocation_state)
) ENGINE=InnoDB;
