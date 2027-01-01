from lab import ROOT,OUT,remote
import subprocess,sys,shlex,csv,json,re,secrets,hashlib,datetime
MYSQL='/export/server/mysql/bin/mysql --login-path=olist -BN --default-character-set=utf8mb4 olist_biz'
BASE='/user/hadoop/olist4'
HDFS='hdfs://hadoop01:8020'
def schema():
    ddl=(ROOT/'sql/phase3/01_schema.sql').read_text(encoding='utf8')
    return {name:re.findall(r'^ ([a-z_]+) ([A-Z]+(?:\([0-9,]+\))?)',body,re.M)
            for name,body in re.findall(r'CREATE TABLE (\w+) \((.*?)\) ENGINE',ddl,re.S)}
def stmt(table,small):
    fields=[]
    for name,typ in schema()[table]:
        # HEX transport protects embedded LF, CR, delimiters and literal null markers.
        expr=f'HEX({name})' if typ.startswith(('TEXT','VARCHAR')) else f'CAST({name} AS CHAR)'
        fields.append(f"IFNULL({expr},'__NULL__') AS {name}")
    return 'SELECT '+','.join(fields)+' FROM '+table+(' ORDER BY order_id LIMIT 100' if small else '')
def job(t,folder,small):
    return {'job':{'setting':{'speed':{'channel':1},'errorLimit':{'record':0}},'content':[{
        'reader':{'name':'mysqlreader','parameter':{'username':'TEMP_USER','password':'TEMP_PASSWORD','connection':[{
        'jdbcUrl':['jdbc:mysql://192.168.46.148:3306/olist_biz?useUnicode=true&characterEncoding=utf8&useSSL=true&requireSSL=true&enabledTLSProtocols=TLSv1.2&verifyServerCertificate=false'],
        'querySql':[stmt(t,small)]}]}},
        'writer':{'name':'hdfswriter','parameter':{'defaultFS':HDFS,'path':folder+'/'+t,'fileType':'text','fileName':t,
        'column':[{'name':k,'type':'string'} for k,_ in schema()[t]],'writeMode':'nonConflict','fieldDelimiter':'\t','encoding':'UTF-8'}}
    }]}}
def sql(s):
    return remote(148,MYSQL,data=(s+';\n').encode(),quiet=True)
def run():
    small=sys.argv[1]=='sample'
    if not small and sys.argv[1]!='all': raise ValueError('sample or all')
    batch=('test_' if small else 'raw_')+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    folder=BASE+'/'+batch
    tabs=['orders'] if small else list(schema())
    ref=json.loads((ROOT/'reports/phase3/mysql_check.json').read_text())['results']
    config=ROOT/'sql/phase4/datax'
    config.mkdir(exist_ok=True)
    remote(147,'set -e; hdfs dfs -mkdir -p '+BASE+'; hdfs dfs -chmod 750 '+BASE+'; hdfs dfs -mkdir '+folder+'; hdfs dfs -mkdir '+' '.join(folder+'/'+t for t in tabs),user=True)
    username='ol4_'+secrets.token_hex(5)
    who=f"'{username}'@'192.168.46.147'"
    pw=secrets.token_hex(20)+'Aa9!'
    sql(f"CREATE USER {who} IDENTIFIED BY '{pw}' REQUIRE SSL")
    manifest={'batch':batch,'folder':folder,'tables':{}}
    try:
        sql(f"GRANT SELECT ON olist_biz.* TO {who}")
        for t in tabs:
            spec=json.dumps(job(t,folder,small),indent=2)
            (config/(('sample_' if small else '')+t+'.json')).write_text(spec,encoding='utf8')
            payload=spec.replace('TEMP_PASSWORD',pw).replace('TEMP_USER',username).encode()
            cmd="""umask 077; f=$(mktemp /tmp/olist4.XXXXXXXX.json) || exit 1
trap 'rm -f -- "$f"' EXIT
cat > "$f"
timeout 300 python3 /export/server/datax/bin/datax.py -j '-Xms128m -Xmx384m' "$f" 2>&1
"""
            # Only retain sanitized output on the workstation.
            output=remote(147,'( '+cmd+' ); echo "DX_EXIT=$?"',data=payload,user=True,quiet=True)
            output=output.replace(pw,'[redacted]').replace(username,'[temporary]').replace('\r','')
            (OUT/(batch+'_'+t+'.log')).write_text(output,encoding='utf8')
            counts=re.findall(r'读出记录总数\s*[:：]\s*(\d+)',output)
            n=100 if small else ref['counts.'+t][0]
            if 'DX_EXIT=0' not in output or not counts or int(counts[-1])!=n or not re.search('读写失败总数\\s*[:：]\\s*0',output):
                print(output[-1400:])
                raise ValueError(t+' DataX count/exit mismatch')
            manifest['tables'][t]=n
            print(batch,t,n,flush=True)
        if small:
            actual=remote(147,'hdfs dfs -cat '+folder+'/orders/ord*',user=True,quiet=True)
            expected=sql(stmt('orders',True))
            assert sorted(actual.splitlines())==sorted(expected.splitlines()) and len(expected.splitlines())==100
            manifest['sample_equal']=True
        (OUT/('sample.json' if small else 'extract.json')).write_text(json.dumps(manifest,indent=2),encoding='utf8')
    finally:
        sql(f'DROP USER {who}')
        print('Temporary SELECT account removed',flush=True)
if __name__=='__main__': run()


