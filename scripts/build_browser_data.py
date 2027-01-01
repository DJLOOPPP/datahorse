from pathlib import Path
import csv
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]
SRC=ROOT/'data'/'tableau'
OUT=ROOT/'reports'/'tableau'/'data'
OUT.mkdir(parents=True,exist_ok=True)
def read(name):
    with (SRC/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(name,fields,rows):
    with (OUT/name).open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
# Safe aggregated sources for the browser dashboard
rows=read('olist_ads_overview_month.csv'); write('overview.csv',list(rows[0]),rows)
rows=read('olist_ads_category_month.csv');
agg=defaultdict(lambda:[0,0])
for r in rows: agg[r['category_label']][0]+=float(r.get('goods_amount') or 0); agg[r['category_label']][1]+=float(r.get('order_count') or 0)
write('category.csv',['category_label','goods_amount','order_count'],[{'category_label':k,'goods_amount':round(v[0],2),'order_count':round(v[1])} for k,v in agg.items()])
rows=read('olist_ads_seller_month.csv'); agg=defaultdict(lambda:[0,0,0])
for r in rows: agg[r['seller_id']][0]+=float(r.get('goods_amount') or 0);agg[r['seller_id']][1]+=float(r.get('ontime_order_count') or 0);agg[r['seller_id']][2]+=float(r.get('eligible_order_count') or 0)
ordered=sorted(agg.items(),key=lambda x:x[1][0],reverse=True)[:100]
write('seller.csv',['seller_id','goods_amount','ontime_order_count','eligible_order_count'],[{'seller_id':f'Seller {i+1:03d}','goods_amount':round(v[1][0],2),'ontime_order_count':round(v[1][1]),'eligible_order_count':round(v[1][2])} for i,(_,v) in enumerate(ordered)])
rows=read('olist_ads_user_month.csv'); agg=defaultdict(lambda:[0,0])
for r in rows: agg[r['order_month']][0]+=float(r.get('is_repeat_buyer') or 0);agg[r['order_month']][1]+=float(r.get('is_returning_buyer') or 0)
write('user.csv',['order_month','is_repeat_buyer','is_returning_buyer'],[{'order_month':k,'is_repeat_buyer':round(v[0]),'is_returning_buyer':round(v[1])} for k,v in sorted(agg.items())])
rows=read('olist_ads_payment_month.csv'); agg=defaultdict(lambda:[0,0])
for r in rows: agg[r['payment_type']][0]+=float(r.get('payment_amount') or 0);agg[r['payment_type']][1]+=float(r.get('payment_count') or 0)
write('payment.csv',['payment_type','payment_amount','payment_count'],[{'payment_type':k,'payment_amount':round(v[0],2),'payment_count':round(v[1])} for k,v in agg.items()])
rows=read('olist_ads_fulfillment_month.csv'); agg=defaultdict(lambda:[0,0,0])
for r in rows: agg[r['customer_state']][0]+=float(r.get('ontime_order_count') or 0);agg[r['customer_state']][1]+=float(r.get('eligible_order_count') or 0);agg[r['customer_state']][2]+=float(r.get('order_count') or 0)
write('fulfillment.csv',['customer_state','ontime_order_count','eligible_order_count','order_count'],[{'customer_state':k,'ontime_order_count':round(v[0]),'eligible_order_count':round(v[1]),'order_count':round(v[2])} for k,v in agg.items()])
