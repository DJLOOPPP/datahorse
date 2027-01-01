from pathlib import Path
import pandas as pd, json, csv
root=Path('data/warehouse')/json.loads(Path('reports/phase4/backup.json').read_text())['batch']
files=list(root.rglob('*.parquet'))
print('parquet',len(files))
o=pd.read_parquet(root/'dwd_order',columns=['order_id','order_purchase_timestamp','order_status','order_approved_at','order_delivered_customer_date','order_delivered_carrier_date','order_estimated_delivery_date']).set_index('order_id').sort_index()
r=pd.read_csv('data/raw/olist_orders_dataset.csv',keep_default_na=False).set_index('order_id').sort_index()
assert r.index.equals(o.index)
for c in o:
 if c=='order_status': continue
 x=o[c].dt.tz_localize('UTC').dt.tz_convert('Asia/Shanghai').dt.strftime('%Y-%m-%d %H:%M:%S').fillna('')
 print(c,int((x!=r[c]).sum()))
 assert x.equals(r[c])
print('orders',len(o))
Path('reports/phase4/time_check.json').write_text(json.dumps({'orders':len(o),'timestamp_fields':[c for c in o if c!='order_status'],'mismatches':0},indent=2))

