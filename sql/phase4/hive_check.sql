USE olist_dw;
SET hive.fetch.task.conversion=more;
SET hive.fetch.task.conversion.threshold=268435456;
SHOW TABLES;
SHOW PARTITIONS dwd_order;
SELECT order_id,order_purchase_timestamp FROM ods_orders WHERE order_id='e481f51cbdc54678b7cc49136f2d6af7' LIMIT 1;
SELECT order_id,item_rows,payment_rows,due_amount,paid_amount,match_status FROM dwd_reconciliation
WHERE order_month='2018-07' AND order_id='32e4fa9bb468884309b58b9348de70c3' LIMIT 1;
SELECT order_id,purchase_date,delay_days,eligible FROM dwd_fulfillment
WHERE order_month='2017-10' AND order_id='e481f51cbdc54678b7cc49136f2d6af7' LIMIT 1;
SELECT date_key,calendar_month FROM dim_date WHERE date_key=20171002 LIMIT 1;
