from pathlib import Path
import pandas as pd
import hashlib,zipfile
from decimal import Decimal
root=Path(__file__).resolve().parents[1]
out=root/'reports'
out.mkdir(exist_ok=True)
z=root/'data/olist.zip'
digest=lambda b: hashlib.sha256(b).hexdigest()
tables={}; inventory=[]; fields=[]
with zipfile.ZipFile(z) as archive:
    assert archive.testzip() is None
    for name in sorted(archive.namelist()):
        p=root/'data/raw'/name
        h=digest(p.read_bytes())
        assert h==digest(archive.read(name))
        k=p.stem.removeprefix('olist_').removesuffix('_dataset')
        d=tables[k]=pd.read_csv(p,dtype=str,keep_default_na=False)
        inventory.append([name,len(d),len(d.columns),d.duplicated().sum(),h])
        for c in d:
            v=d[c].str.strip()
            fields.append([k,c,len(v),v.eq('').sum(),v[v!=''].nunique()])
def save(rows,cols,name):
    df=pd.DataFrame(rows,columns=cols.split())
    df.to_csv(out/name,index=False,encoding='utf-8-sig')
    return df
inv=save(inventory,'文件 行数 字段数 完全重复行 SHA256','inventory.csv')
save(fields,'表 字段 行数 空白数 非空去重数','fields.csv')
o,i,p,r=[tables[x] for x in ['orders','order_items','order_payments','order_reviews']]
assert len(tables)==9 and o.order_id.is_unique and o.order_id.ne('').all()
def cents(v): return int(Decimal(v)*100)
i['amt']=i.price.map(cents)+i.freight_value.map(cents)
p['paid']=p.payment_value.map(cents)
a=o.set_index('order_id')[['order_status','order_purchase_timestamp']].join(i.groupby('order_id').amt.agg(['size','sum']).rename(columns={'size':'items','sum':'due_cents'})).join(p.groupby('order_id').paid.agg(['size','sum']).rename(columns={'size':'payments','sum':'paid_cents'}))
a['gap_cents']=a.paid_cents-a.due_cents
bad=a[a.gap_cents.ne(0)]
bad.to_csv(out/'exceptions.csv',encoding='utf-8-sig',float_format='%.0f')
multi=a[(a['items']>1)&(a.payments>1)]
multi.to_csv(out/'multi.csv',encoding='utf-8-sig',float_format='%.0f')
checks=[]
for t,key in [('order_items','order_id order_item_id'),('order_payments','order_id payment_sequential'),('customers','customer_id'),('products','product_id'),('sellers','seller_id')]:
    checks.append([t+' 重复键 '+key,tables[t].duplicated(key.split()).sum()])
for t,k,b in [('order_items','order_id','orders'),('order_payments','order_id','orders'),('order_reviews','order_id','orders'),('orders','customer_id','customers'),('order_items','seller_id','sellers'),('order_items','product_id','products')]:
    checks.append([t+' → '+b+' 未匹配行',(~tables[t][k].isin(tables[b][k])).sum()])
checks.extend([['缺商品明细的订单',a['items'].isna().sum()],['缺支付记录的订单',a.payments.isna().sum()],['两侧齐全但金额不同',bad.gap_cents.notna().sum()],['有多条评价的订单',(r.order_id.value_counts()>1).sum()]])
ch=save(checks,'检查 数量','checks.csv')
m=o.order_purchase_timestamp.str[:7].value_counts().sort_index()
m.to_csv(out/'monthly.csv',index_label='month')
print(ch,inv.iloc[:,:3],len(multi),len(bad),o.order_purchase_timestamp.agg(['min','max']))
bars=''.join(f'<div><span>{k}</span><i style="width:{v/m.max()*75}%"></i>{v:,}</div>' for k,v in m.items())
def table(d):return d.to_html(index=False,border=0)
html=f"""<!doctype html><html lang="zh"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Olist ｜ 源数据核验</title>
<style>body{{background:#eff4f6;color:#16314a;font:15px/1.7 "Microsoft YaHei",sans-serif;margin:4% auto;padding:0 4%;max-width:1040px}}section,article{{background:white;padding:22px;border-radius:12px;margin:14px 0;overflow:auto}}main{{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:12px}}b{{display:block;font-size:32px;color:#08776e}}i{{display:inline-block;background:#188d86;height:11px;margin-right:8px;border-radius:2px}}span{{display:inline-block;width:78px}}table{{width:100%;white-space:nowrap}}td,th{{text-align:left;padding:6px;border-bottom:1px solid #eaf0f4}}a{{color:#08776e}}h2{{margin-top:0}}div{{font-variant-numeric:tabular-nums}}</style>
OLIST　 /　01　源数据核验　·　<a href="https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce">Kaggle 原始数据</a>
<h1>订单覆盖与金额核对</h1>{m.index[0]} — {m.index[-1]}　按下单时间统计，含取消及未完成订单。仅显示有记录的月份，首尾月份可能不完整。
<main><article>订单总数<b>{len(a):,}</b></article><article>两侧金额相等<b>{a.gap_cents.eq(0).sum():,}</b></article><article>待复核订单<b>{len(bad):,}</b></article><article>多明细且多支付<b>{len(multi):,}</b></article></main>
<section><h2>逐单核对</h2>差额（分）＝ 支付合计 − 商品价合计 − 运费合计。两侧分别按订单汇总，缺记录保留为空。待复核包括缺记录或差额非零的订单，不能据此认定发生退款。<p>多明细且多支付的订单直接关联会放大金额。此类订单与待复核订单可能重叠。</p>
<a href="exceptions.csv">待复核订单</a>　<a href="multi.csv">多明细多支付样本</a>{table(ch)}</section>
<section><h2>月度下单量</h2>{bars}</section><section><h2>订单状态分布</h2>{table(o.order_status.value_counts().rename_axis('状态').reset_index(name='订单数'))}</section>
<section><h2>原始文件清单</h2>压缩包 CRC 及各文件解压前后 SHA-256 比对通过。完全重复行按所有字段判断，原始记录均已保留。{table(inv.iloc[:,:4])}<a href="fields.csv">字段探查</a>　<a href="inventory.csv">文件校验值</a><p style="overflow-wrap:anywhere">ZIP SHA-256　{digest(z.read_bytes())}</p></section></html>"""
(out/'index.html').write_text(html,encoding='utf8')
