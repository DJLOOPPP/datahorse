from pathlib import Path
import csv
from collections import defaultdict
ROOT=Path(__file__).resolve().parents[1]; SRC=ROOT/'data'/'tableau'; OUT=ROOT/'reports'/'tableau'/'data'; OUT.mkdir(parents=True,exist_ok=True)
def read(n):
 with (SRC/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def write(n,fields,rows):
 with (OUT/n).open('w',encoding='utf-8',newline='') as f:
  w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
def val(r,k):return float(r.get(k) or 0)
rows=read('olist_ads_overview_month.csv');write('overview.csv',list(rows[0]),rows)
rows=read('olist_ads_category_month.csv');a=defaultdict(lambda:[0,0])
for r in rows:a[(r['order_month'],r['category_label'])][0]+=val(r,'goods_amount');a[(r['order_month'],r['category_label'])][1]+=val(r,'order_count')
write('category.csv',['order_month','category_label','goods_amount','order_count'],[{'order_month':k[0],'category_label':k[1],'goods_amount':round(v[0],2),'order_count':round(v[1])} for k,v in a.items()])
rows=read('olist_ads_seller_month.csv');a=defaultdict(lambda:[0,0,0])
for r in rows:a[(r['order_month'],r['seller_id'])][0]+=val(r,'goods_amount');a[(r['order_month'],r['seller_id'])][1]+=val(r,'ontime_order_count');a[(r['order_month'],r['seller_id'])][2]+=val(r,'eligible_order_count')
ordered=sorted(a.items(),key=lambda x:x[1][0],reverse=True)[:200]
write('seller.csv',['order_month','seller_id','goods_amount','ontime_order_count','eligible_order_count'],[{'order_month':k[0],'seller_id':f'Seller {i+1:03d}','goods_amount':round(v[0],2),'ontime_order_count':round(v[1]),'eligible_order_count':round(v[2])} for i,(k,v) in enumerate(ordered)])
rows=read('olist_ads_user_month.csv');a=defaultdict(lambda:[0,0])
for r in rows:a[r['order_month']][0]+=val(r,'is_repeat_buyer');a[r['order_month']][1]+=val(r,'is_returning_buyer')
write('user.csv',['order_month','is_repeat_buyer','is_returning_buyer'],[{'order_month':k,'is_repeat_buyer':round(v[0]),'is_returning_buyer':round(v[1])} for k,v in sorted(a.items())])
rows=read('olist_ads_payment_month.csv');a=defaultdict(lambda:[0,0])
for r in rows:a[(r['order_month'],r['payment_type'])][0]+=val(r,'payment_amount');a[(r['order_month'],r['payment_type'])][1]+=val(r,'payment_count')
write('payment.csv',['order_month','payment_type','payment_amount','payment_count'],[{'order_month':k[0],'payment_type':k[1],'payment_amount':round(v[0],2),'payment_count':round(v[1])} for k,v in a.items()])
rows=read('olist_ads_fulfillment_month.csv');a=defaultdict(lambda:[0,0,0])
for r in rows:a[(r['order_month'],r['customer_state'])][0]+=val(r,'ontime_order_count');a[(r['order_month'],r['customer_state'])][1]+=val(r,'eligible_order_count');a[(r['order_month'],r['customer_state'])][2]+=val(r,'order_count')
write('fulfillment.csv',['order_month','customer_state','ontime_order_count','eligible_order_count','order_count'],[{'order_month':k[0],'customer_state':k[1],'ontime_order_count':round(v[0]),'eligible_order_count':round(v[1]),'order_count':round(v[2])} for k,v in a.items()])
