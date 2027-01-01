from lab import ROOT,OUT
import csv,json,sys
def readrows(p):
    with open(p,encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def main():
    build=json.loads((OUT/'build.json').read_text())
    result=(OUT/build['log']).read_text(encoding='utf8').splitlines()
    source=json.loads((OUT/'extract.json').read_text())
    assert build['raw']==source['batch']
    expected={'ods_'+k:n for k,n in source['tables'].items()}
    expected.update(dim_date=1461,dim_customer=99441,dim_seller=3095,dim_product=32951,
        dwd_order=99441,dwd_order_item=112650,dwd_payment=103886,dwd_review=99224,dwd_reconciliation=99441,dwd_fulfillment=99441)
    tables={}; tests={}; details={}; ddl=[]
    for line in result:
        if line.startswith('DDL|'):ddl.append(line[4:])
        if line.startswith('APPLICATION|'):build['application']=line.split('|')[1]
        if line.startswith('TABLE|'):
            _,k,n,m=line.split('|')
            tables[k]=dict(rows=int(n),partitions=int(m))
        if line.startswith('TEST|'):
            _,k,*v=line.split('|')
            if k=='orders':
                order=v.pop(0)
                assert order not in details
                details[order]=v
            else:
                if k in ('sales','review'): k+='.'+v.pop(0)
                assert k not in tests
                tests[k]=[float(x) if '.' in x else int(x) for x in v]
    assert len(tables)==20 and len(ddl)==40
    assert tests['geo'][0]==1000163 and tests['geo'][1]==tests['geo'][2]
    expected['dim_zip']=tests['geo'][1]
    assert {k:x['rows'] for k,x in tables.items()}==expected,tables
    checks=json.loads((ROOT/'reports/phase3/mysql_check.json').read_text())['results']
    compare={k:v for k,v in checks.items() if k.startswith('sales.') or k=='audit'}
    compare.update(quality=[96478,95832,1275,96470,89936,93358],
      keys=[112650]*4,keys_pay=[103886]*2,keys_review=[99224,98673,98673,40977],
      keys_order=[99441,99441,96096],totals=[1322149811,219827564,110197])
    for i,x in enumerate(json.loads((ROOT/'reports/phase2/preview.json').read_text(encoding='utf8'))['delay'].values()):
        compare['review.'+str(i)]=[x['size'],x['count'],x['mean']]
    # MySQL loader maps exactly empty strings to NULL, retaining whitespace verbatim.
    empties={}
    for f in (ROOT/'data/raw').glob('*.csv'):
        table=f.stem.removeprefix('olist_').removesuffix('_dataset')
        with f.open(encoding='utf-8-sig',newline='') as fd:
            reader=csv.reader(fd)
            columns=next(reader)
            counts=[0]*len(columns)
            for row in reader:
                for i,value in enumerate(row):
                    if value=='': counts[i]+=1
            for k,n in zip(columns,counts): empties[table,k]=n
    for line in (ROOT/'sql/phase4/sources.tsv').read_text().splitlines():
        name,cols=line.split('\t')
        compare['nulls.'+name]=[0 if c=='source_row' else empties[name,c] for c in cols.split(',')]
    for k,v in compare.items():
        if tests.get(k)!=v: raise ValueError((k,v,tests.get(k)))
    orders={}
    for file in ['exceptions.csv','multi.csv']:
        for r in readrows(ROOT/'reports'/file):orders[r['order_id']]=[r[k] or 'NULL' for k in ('items','due_cents','payments','paid_cents')]
    assert orders==details and len(details)==1615
    report={'build':build,'tables':tables,'tests':tests,'details_compared':len(details)}
    (OUT/'validation.json').write_text(json.dumps(report,indent=2),encoding='utf8')
    ddl=["CREATE DATABASE olist_dw LOCATION '/user/hadoop/olist4/hive_warehouse';","USE olist_dw;"]+ddl
    (ROOT/'sql/phase4/hive.sql').write_text('\n'.join(ddl)+'\n',encoding='utf8')
    print('PASS',build['application'],len(tables),'tables',len(details),'order details')
if __name__=='__main__':main()
