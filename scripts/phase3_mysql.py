"""Load the pinned CSV release into a new olist_biz schema, then compare independent baselines."""
from pathlib import Path
import argparse,csv,hashlib,subprocess,json,re,datetime,sys
ROOT=Path(__file__).resolve().parents[1]
SQL=ROOT/'sql/phase3'
OUT=ROOT/'reports/phase3'
OUT.mkdir(exist_ok=True,parents=True)
def rows(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        return list(csv.DictReader(f))
def table(p):
    return p.stem.removeprefix('olist_').removesuffix('_dataset')
def verify_files():
    files={}
    for item in rows(ROOT/'reports/inventory.csv'):
        p=ROOT/'data/raw'/item['文件']
        if hashlib.sha256(p.read_bytes()).hexdigest()!=item['SHA256']:
            raise ValueError(f'Unexpected source version: {p}')
        files[table(p)]=(p,int(item['行数']))
    if len(files)!=9: raise ValueError('Expected nine source tables')
    return files

def literal(v):
    if not v: return 'NULL'
    # Preserves embedded CR/LF and quotes without client-side command interpretation.
    if any(x in v for x in ("'",chr(92),chr(13),chr(10),chr(0),chr(26))):
        return '0x'+v.encode().hex()
    return "'"+v+"'"

def load_stream(files):
    yield (SQL/'01_schema.sql').read_bytes()
    yield b"SET SESSION sql_mode='STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION';\n"
    for name,(p,expected) in files.items():
        print(f'Loading {name} ({expected:,})',flush=True)
        with p.open(encoding='utf-8-sig',newline='') as f:
            reader=csv.reader(f,strict=True)
            fields=next(reader)
            add=name in ('geolocation','order_reviews')
            if add: fields.insert(0,'source_row')
            if not all(re.fullmatch('[a-z_]+',v) for v in fields): raise ValueError(fields)
            prefix=f'INSERT INTO {name} ('+','.join(fields)+') VALUES '
            batch=[]
            count=0
            yield b'START TRANSACTION;\n'
            for count,row in enumerate(reader,1):
                if add: row.insert(0,str(count))
                if len(row)!=len(fields): raise ValueError((name,count))
                batch.append('('+','.join(map(literal,row))+')')
                if len(batch)==1000:
                    yield (prefix+','.join(batch)+';\n').encode()
                    batch=[]
            if count!=expected: raise ValueError((name,count,expected))
            if batch: yield (prefix+','.join(batch)+';\n').encode()
            yield b'COMMIT;\n'

def expected_values(files):
    expected={('counts',k):[n] for k,(_,n) in files.items()}
    expected[('orphan','')]=[0]*6
    a=json.loads((ROOT/'reports/phase2/audit.json').read_text())
    expected[('audit','')]=[a[k] for k in 'all_orders missing_items missing_payments matched mismatch payments_cents'.split()]
    for r in rows(ROOT/'reports/phase2/reference.csv')[1:]:
        expected[('sales','ALL' if r['scope']=='默认窗口' else r['scope'])]=[int(r[k]) for k in
            'orders goods_cents freight_cents lines buyers multi eligible ontime'.split()]
    return expected

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['preflight','load','check'])
    parser.add_argument('--ssh',help='configured user@host with working MySQL defaults')
    parser.add_argument('--identity',type=Path)
    parser.add_argument('--user')
    parser.add_argument('--login-path')
    parser.add_argument('--defaults-file',type=Path)
    parser.add_argument('--host')
    parser.add_argument('--port',type=int)
    args=parser.parse_args()
    files=verify_files()
    if args.mode=='preflight':
        print('Prepared bytes:',sum(map(len,load_stream(files))))
        return
    client=['/export/server/mysql/bin/mysql' if args.ssh else 'mysql']
    if args.defaults_file: client+=['--defaults-file='+str(args.defaults_file)]
    if args.login_path: client+=['--login-path='+args.login_path]
    if args.user: client+=['--user='+args.user]
    if args.host: client+=['--host='+args.host]
    if args.port: client+=['--port='+str(args.port)]
    client+=['--batch','--raw','--skip-column-names','--skip-reconnect','--binary-mode','--default-character-set=utf8mb4','--connect-timeout=8']
    if args.ssh:
        import shlex
        client=['ssh']+(['-i',str(args.identity),'-o','IdentitiesOnly=yes'] if args.identity else [])+['-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',args.ssh,shlex.join(client)]
    def query(data):
        return subprocess.run(client,input=data,stdout=subprocess.PIPE,check=True).stdout.decode('utf8').strip()
    server=query(b'SELECT @@hostname,VERSION(),@@port;')
    if args.defaults_file and server.endswith('\t0'): server='local-shared-memory\t'+server.split('\t',1)[1]
    print('Server:',server,flush=True)
    if args.mode=='load':
        # CREATE DATABASE without IF NOT EXISTS stops accidental overwrites.
        with subprocess.Popen(client,stdin=subprocess.PIPE) as proc:
            for chunk in load_stream(files): proc.stdin.write(chunk)
            proc.stdin.close()
            if proc.wait(): raise RuntimeError('Import failed. Inspect before retrying.')
    actual={}
    for line in query((SQL/'02_check.sql').read_bytes()).splitlines():
        tag,*parts=line.split('\t')
        key=(tag,parts.pop(0) if tag in ('counts','sales') else '')
        if key in actual: raise ValueError(key)
        actual[key]=list(map(int,parts))
    expected=expected_values(files)
    if expected!=actual:
        raise ValueError([(k,expected.get(k),actual.get(k)) for k in expected.keys()|actual.keys() if expected.get(k)!=actual.get(k)])
    wanted={}
    for file in ('exceptions.csv','multi.csv'):
        for row in rows(ROOT/'reports'/file):
            wanted[row['order_id']]=[row[k] or 'NULL' for k in ('items','due_cents','payments','paid_cents')]
    detail=query(b'USE olist_biz;\n'+(SQL/'03_order_detail.sql').read_bytes()).splitlines()
    found={k:v for k,*v in (line.split('\t') for line in detail)}
    if found!=wanted or len(found)!=len(detail): raise ValueError('Order details differ')
    report=dict(orders_compared=len(found),server=server.split('\t'),checked_at=datetime.datetime.now().astimezone().isoformat(),
        checks=sum(map(len,actual.values())),total_rows=sum(n for _,n in files.values()),
        labels={'sales':'orders goods_cents freight_cents lines buyers multi eligible ontime',
                'audit':'all_orders missing_items missing_payments matched mismatch payments_cents',
                'orphan':'orders_customers items_orders items_products items_sellers payments_orders reviews_orders'},
        results={'.'.join(k).strip('.'):v for k,v in actual.items()})
    target='local_mysql_check.json' if server.startswith('local-shared-memory') else 'mysql_check.json'
    (OUT/target).write_text(json.dumps(report,indent=2),encoding='utf8')
    print('PASS',report['checks'],'checks;',report['total_rows'],'source rows')
if __name__=='__main__': main()


