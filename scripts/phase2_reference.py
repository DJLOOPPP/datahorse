"""Recompute phase 2 reference results directly from the raw Olist CSVs."""
from pathlib import Path
import pandas as pd
from decimal import Decimal
import json

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/'reports/phase2'
OUT.mkdir(exist_ok=True, parents=True)
def read(name):
    return pd.read_csv(ROOT/'data/raw'/f'olist_{name}_dataset.csv',dtype=str,keep_default_na=False)
def cents(s):
    x=Decimal(s)*100
    assert x==int(x)
    return int(x)

def compute():
    o,c,i,p,r,g=map(read,['orders','customers','order_items','order_payments','order_reviews','products'])
    o=o.merge(c[['customer_id','customer_unique_id','customer_state']],how='left',validate='1:1').set_index('order_id')
    assert o.customer_unique_id.notna().all() and o.index.is_unique
    i=i.merge(g[['product_id','product_category_name']],how='left',validate='m:1')
    i['goods']=i.price.map(cents)
    i['ship']=i.freight_value.map(cents)
    p['cash']=p.payment_value.map(cents)
    r=r.sort_values(['order_id','review_answer_timestamp','review_creation_date','review_id','review_score'],ascending=[True,False,False,True,True])
    score=r.drop_duplicates('order_id').set_index('order_id').review_score.astype(int)
    x=i.groupby('order_id').agg(goods=('goods','sum'),ship=('ship','sum'),n=('seller_id','nunique'),lines=('goods','size'))
    y=p.groupby('order_id').cash.sum()
    o=o.join(x).join(y).join(score)
    o['gap']=o.cash-o.goods-o.ship
    o['month']=o.order_purchase_timestamp.str[:7]
    o['start']=pd.to_datetime(o.order_purchase_timestamp)
    o['end']=pd.to_datetime(o.order_delivered_customer_date)
    o['eta']=pd.to_datetime(o.order_estimated_delivery_date)
    o['days']=(o.end-o.start).dt.total_seconds()/86400
    o['late']=(o.end.dt.normalize()-o.eta.dt.normalize()).dt.days
    d=o[o.order_status=='delivered']
    assert d.goods.notna().all()
    w=d[d.month.between('2017-01','2018-08')]
    rows=[]
    for tag,t in [('全量',d),('默认窗口',w),*w.groupby('month')]:
        j=i[i.order_id.isin(t.index)]
        a=t[t.days.ge(0)&t.late.notna()]
        users=t.customer_unique_id.value_counts()
        single=t[t.n.eq(1)]
        b=t.groupby('customer_state').goods.sum().sort_values(ascending=False)
        cat=j.groupby('product_category_name').goods.sum().sort_values(ascending=False)
        assert j.goods.sum()==t.goods.sum()
        rows.append(dict(scope=tag,orders=len(t),goods_cents=int(t.goods.sum()),freight_cents=int(t.ship.sum()),
            lines=len(j),buyers=len(users),repeat=int(users.ge(2).sum()),sellers=j.seller_id.nunique(),
            multi=int(t.n.gt(1).sum()),single=len(single),reviewed=int(t.review_score.count()),
            eligible=len(a),ontime=int(a.late.le(0).sum()),late=int(a.late.gt(0).sum()),
            duration_days=round(a.days.mean(),4),top_state=b.index[0],top_state_cents=int(b.iloc[0]),
            top_category=cat.index[0],top_category_cents=int(cat.iloc[0]),missing_cat=int(j.product_category_name.eq('').sum())))
    df=pd.DataFrame(rows)
    df.to_csv(OUT/'reference.csv',encoding='utf-8-sig',index=False)
    full=o.gap
    stats=dict(all_orders=len(o),missing_items=int(o.goods.isna().sum()),missing_payments=int(o.cash.isna().sum()),
        matched=int(full.eq(0).sum()),mismatch=int((full.notna()&full.ne(0)).sum()),
        payments_cents=int(p.cash.sum()),multi_all=int(o.n.gt(1).sum()),bad_missing_both=int((o.goods.isna()&o.cash.isna()).sum()),
        multi_review=int(r.order_id.value_counts().gt(1).sum()),missing_end=int(d.end.isna().sum()),negative=int(d.days.lt(0).sum()))
    assert stats['bad_missing_both']==0 and stats['matched']+stats['mismatch']+stats['missing_items']+stats['missing_payments']==len(o)
    assert stats['matched']==len(o)-len(pd.read_csv(ROOT/'reports/exceptions.csv'))
    assert (df.eligible==df.ontime+df.late).all() and len(df)==22
    assert w.goods.sum()==df.iloc[2:].goods_cents.sum()
    (OUT/'audit.json').write_text(json.dumps(stats,indent=2),encoding='utf8')
    print(df.head(2).T,stats)
    # Preview data for the six design cards. Only 06 uses all statuses and dates.
    wi=i[i.order_id.isin(w.index)]
    cat=wi.groupby(wi.product_category_name.replace('','未分类')).goods.sum().sort_values(ascending=False)
    active=w.customer_unique_id.value_counts()
    seller=wi.groupby('seller_id').goods.sum().sort_values(ascending=False)
    valid=w[w.days.ge(0)&w.late.notna()]
    delay=pd.cut(valid.late,[-float('inf'),0,3,7,float('inf')],labels=['准时或提前','迟 1–3 天','迟 4–7 天','迟 8 天及以上'])
    rates=valid.groupby(delay,observed=False).review_score.agg(['size','count','mean'])
    assert rates['size'].sum()==len(valid) and rates['count'].sum()==valid.review_score.count()
    assert sum(cat)==sum(seller)==w.goods.sum()
    method=p.groupby('payment_type').cash.sum().sort_values(ascending=False)
    assert method.sum()==o.cash.sum()
    previews={
        'monthly':dict(zip(df.scope[2:],df.goods_cents[2:]/100)),
        'category':(cat.head(6)/100).to_dict(),
        'frequency':{'1 单':int((active==1).sum()),'2 单':int((active==2).sum()),'3 单':int((active==3).sum()),'4 单及以上':int((active>=4).sum())},
        'seller':(seller.head(5)/100).to_dict(),
        'delay':rates.round(4).to_dict('index'),
        'pay':(method/100).to_dict()
    }
    assert sum(previews['frequency'].values())==len(active)
    (OUT/'preview.json').write_text(json.dumps(previews,ensure_ascii=False,indent=2),encoding='utf8')

if __name__=='__main__':
    compute()

