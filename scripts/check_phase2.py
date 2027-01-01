"""Cross-check the review figures with independent SQL on raw CSVs. No persistent DB."""
from pathlib import Path
import sqlite3,csv,json
from decimal import Decimal
root=Path(__file__).resolve().parents[1]
out=root/'reports/phase2'
db=sqlite3.connect(':memory:')
for name,columns in {
    'orders':'order_id customer_id order_status order_purchase_timestamp order_delivered_customer_date order_estimated_delivery_date',
    'customers':'customer_id customer_unique_id',
    'order_items':'order_id price freight_value seller_id',
    'order_payments':'order_id payment_value'
}.items():
    fields=columns.split()
    db.execute(f"CREATE TABLE {name} ({','.join(fields)})")
    with (root/f'data/raw/olist_{name}_dataset.csv').open(encoding='utf8',newline='') as f:
        db.executemany(f"INSERT INTO {name} VALUES ({','.join('?' for _ in fields)})",
          ([int(Decimal(row[k])*100) if k in ('price','freight_value','payment_value') else row[k] for k in fields] for row in csv.DictReader(f)))
db.executescript("""
CREATE TABLE item AS SELECT order_id,sum(price) AS goods,sum(freight_value) AS freight,count(*) AS lines,count(distinct seller_id) AS ns FROM order_items GROUP BY order_id;
CREATE TABLE pay AS SELECT order_id,sum(payment_value) AS paid FROM order_payments GROUP BY order_id;
CREATE TABLE sales AS SELECT substr(order_purchase_timestamp,1,7) AS ym,customer_unique_id AS buyer,goods,freight,lines,ns,
CASE WHEN order_delivered_customer_date>=order_purchase_timestamp THEN date(order_delivered_customer_date)<=date(order_estimated_delivery_date) END AS ok
FROM orders JOIN customers USING(customer_id) JOIN item USING(order_id) WHERE order_status='delivered';
""")
with (out/'reference.csv').open(encoding='utf-8-sig') as f:
    rows=list(csv.DictReader(f))
for row in rows:
    scope=row['scope']
    clause={'全量':'1','默认窗口':"ym BETWEEN '2017-01' AND '2018-08'"}.get(scope,'ym=?')
    sql="""WITH s AS (SELECT * FROM sales WHERE """+clause+""")
    SELECT count(*),sum(goods),sum(freight),sum(lines),count(distinct buyer),sum(ns>1),count(ok),sum(ok),
    (SELECT count(*) FROM (SELECT buyer FROM s GROUP BY buyer HAVING count(*)>1)) FROM s"""
    actual=db.execute(sql,(scope,) if '?' in clause else ()).fetchone()
    expected=tuple(int(row[k]) for k in 'orders goods_cents freight_cents lines buyers multi eligible ontime repeat'.split())
    assert actual==expected,(scope,actual,expected)
totals=db.execute("""SELECT count(*),sum(goods IS NULL),sum(paid IS NULL),sum(goods+freight=paid),sum(goods+freight<>paid),sum(paid)
FROM orders LEFT JOIN item USING(order_id) LEFT JOIN pay USING(order_id)""").fetchone()
audit=json.loads((out/'audit.json').read_text())
assert totals==tuple(audit[k] for k in 'all_orders missing_items missing_payments matched mismatch payments_cents'.split())
assert len(rows)==22
print('PASS: 22 scopes x 9 metrics + 6 reconciliation checks')
