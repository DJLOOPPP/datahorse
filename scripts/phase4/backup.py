"""Make a compressed-columnar local copy of this successful run; verify each partition."""
from lab import OUT,ROOT
import os,re,json,subprocess,shlex,tarfile,shutil,csv,hashlib
from pathlib import Path,PurePosixPath
import pyarrow.parquet as pq
import pandas as pd
from decimal import Decimal
v=json.loads((OUT/'validation.json').read_text())
src=v['build']['target']
batch=src.split('/')[-1]
if not re.fullmatch('hdfs://hadoop01:8020/user/hadoop/olist4/load_[0-9_]+',src):raise ValueError(src)
dest=ROOT/'data'/'warehouse'/batch
dest.mkdir(parents=True,exist_ok=True)
archive=dest.parent/(batch+'.tar')
if not archive.exists():
    cmd="""set -eu
umask 077
work=$(mktemp -d /tmp/olist-export.XXXXXXXX)
cd "$work"
hdfs dfs -get -crc """+src+""" snapshot >&2
tar --exclude='.*' -cf - snapshot
find snapshot -type f -delete
find snapshot -depth -type d -empty -delete
cd /tmp
rmdir "$work"
"""
    args=['ssh','-T','-i',os.environ['OLIST_IDENTITY'],'-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','root@192.168.46.147','su - hadoop -c '+shlex.quote(cmd)]
    tmp=archive.with_suffix('.part')
    with tmp.open('wb') as f:
        subprocess.run(args,stdout=f,timeout=500,check=True)
    tmp.replace(archive)
records=[]
with tarfile.open(archive,'r:') as tf:
    for entry in tf:
        if not entry.isfile() or not entry.name.endswith('.parquet'):continue
        parts=PurePosixPath(entry.name).parts
        if len(parts)!=4 or parts[0]!='snapshot' or parts[1] not in v['tables'] or not re.fullmatch('[a-zA-Z0-9=_./-]+',entry.name) or '..' in parts:
            raise ValueError(entry.name)
        path=dest.joinpath(*parts[1:])
        path.parent.mkdir(exist_ok=True,parents=True)
        with tf.extractfile(entry) as inp, path.open('wb') as out:shutil.copyfileobj(inp,out)
        records.append([parts[1],parts[2],parts[3],pq.ParquetFile(path).metadata.num_rows,path.stat().st_size,hashlib.sha256(path.read_bytes()).hexdigest()])
for table,spec in v['tables'].items():
    files=[r for r in records if r[0]==table]
    assert len(set(r[1] for r in files))==spec['partitions'] and sum(r[3] for r in files)==spec['rows'],table
with (OUT/'parquet_files.csv').open('w',encoding='utf-8-sig',newline='') as f:
    writer=csv.writer(f);writer.writerow(['table','partition','file','rows','bytes','sha256']);writer.writerows(sorted(records))
# Full outer comparison across all order IDs and both monetary components.
def frame(name,cols):
    return pd.concat([pq.ParquetFile(p).read(columns=cols).to_pandas() for p in (dest/name).glob('*/*.parquet')],ignore_index=True)
def raw(name):
    return pd.read_csv(ROOT/'data/raw'/f'olist_{name}_dataset.csv',dtype=str,keep_default_na=False)
orders=raw('orders').set_index('order_id')
items=raw('order_items')
pay=raw('order_payments')
for d,col in [(items,'price'),(items,'freight_value'),(pay,'payment_value')]: d[col]=d[col].map(Decimal)
base=orders[['order_status']].join(items.groupby('order_id')[['price','freight_value']].sum()).join(pay.groupby('order_id').payment_value.sum()).sort_index()
a=frame('dwd_reconciliation',['order_id','order_status','goods_amount','freight_amount','paid_amount']).set_index('order_id').sort_index()
a.columns=base.columns
assert base.index.equals(a.index) and a.index.is_unique
assert ((base==a)|(base.isna()&a.isna())).all().all()
z=frame('dwd_fulfillment',['order_id','delay_days','representative_score','eligible','single_seller_id']).set_index('order_id')
assert z.index.is_unique and z.index.sort_values().equals(base.index)
reviews=frame('dwd_review',['source_row','review_comment_title','review_comment_message']).sort_values('source_row')
rawr=raw('order_reviews')
for c in ('review_comment_title','review_comment_message'):
    assert reviews[c].fillna('').tolist()==rawr[c].tolist(),c
facts=a.rename(columns={'price':'goods_amount','freight_value':'freight_amount','payment_value':'paid_amount'}).join(z)
facts['order_purchase_timestamp']=orders.order_purchase_timestamp
facts['gap_amount']=facts.apply(lambda r:r.paid_amount-r.goods_amount-r.freight_amount if pd.notna(r.paid_amount) and pd.notna(r.goods_amount) else None,axis=1)
facts.to_csv(OUT/'order_details.csv',encoding='utf-8-sig',float_format='%.0f')
result=dict(batch=batch,files=len(records),bytes=sum(r[4] for r in records),orders=len(a),review_text_rows=len(reviews))
(OUT/'backup.json').write_text(json.dumps(result,indent=2))
print(result)
archive.unlink()
