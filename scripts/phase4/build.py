"""Generate typed ODS expressions, upload versioned build inputs, execute Spark SQL."""
from pathlib import Path
from extract import schema, BASE, HDFS
from lab import ROOT,OUT,remote
import io,tarfile,time,json,sys,datetime
SQL=ROOT/'sql/phase4'
def ods():
    sources=[]; statements=[]
    for t,cols in schema().items():
        sources.append(t+'\t'+','.join(k for k,_ in cols))
        select=[]
        for k,typ in cols:
            if typ.startswith(('TEXT','VARCHAR')): expr=f"decode(unhex({k}),'UTF-8')"
            elif typ.startswith('CHAR'): expr=k
            else:
                sqltype='timestamp' if typ=='DATETIME' else typ if typ.startswith('DECIMAL') else 'int'
                expr=f'cast({k} AS {sqltype})'
            select.append(f'{expr} AS {k}')
        statements.append('CREATE TABLE ods_'+t+' AS SELECT\n  '+',\n  '.join(select)+'\nFROM raw_'+t+';')
    (SQL/'sources.tsv').write_text('\n'.join(sources)+'\n',encoding='utf8')
    (SQL/'ods.sql').write_text('\n\n'.join(statements)+'\n',encoding='utf8')
    model=(SQL/'model.sql').read_text(encoding='utf8')
    return '\n'.join(statements)+'\n'+'\n'.join(l for l in model.splitlines() if not l.startswith('--'))
def run():
    built=ods()
    if sys.argv[1]=='generate':return
    config=json.loads((OUT/'extract.json').read_text())
    runid='load_'+datetime.datetime.now().strftime('%Y%m%d_%H%M%S')
    files={'OlistBuild.java':Path(__file__).with_name('OlistBuild.java').read_bytes(),
           'sources.tsv':(SQL/'sources.tsv').read_bytes(),'build.sql':built.encode(),'audit.sql':(SQL/'audit.sql').read_bytes()}
    buf=io.BytesIO()
    with tarfile.open(mode='w:gz',fileobj=buf) as tar:
        for k,v in files.items():
            info=tarfile.TarInfo(k);info.size=len(v)
            tar.addfile(info,io.BytesIO(v))
    target=HDFS+BASE+'/'+runid
    args='--master yarn --deploy-mode client --num-executors 1 --executor-cores 1 --executor-memory 896m --conf spark.yarn.am.memory=512m --conf spark.yarn.populateHadoopClasspath=true --conf spark.yarn.submit.waitAppCompletion=true' if sys.argv[1]=='yarn' else "--master 'local[2]'"
    cmd="""set -eu
umask 027
work=$(mktemp -d /tmp/olistbuild.XXXXXXXX)
cd "$work"
tar -xzf -
export SPARK_DIST_CLASSPATH="$(hadoop classpath)"
export SPARK_HOME=/bigdata/server/spark
javac -encoding UTF-8 -cp "$SPARK_HOME/jars/*:$SPARK_DIST_CLASSPATH" OlistBuild.java
jar cf olist.jar OlistBuild.class
spark-submit """+args+""" --driver-class-path /bigdata/server/hive/lib/jackson-core-asl-1.9.13.jar:/bigdata/server/hive/lib/jackson-mapper-asl-1.9.13.jar --conf spark.executor.extraClassPath=./jackson-core-asl-1.9.13.jar:./jackson-mapper-asl-1.9.13.jar --jars /bigdata/server/hive/lib/jackson-core-asl-1.9.13.jar,/bigdata/server/hive/lib/jackson-mapper-asl-1.9.13.jar --driver-memory 768m --conf spark.ui.enabled=false --conf spark.sql.warehouse.dir=hdfs://hadoop01:8020/user/hadoop/olist4/spark_wh --class OlistBuild olist.jar """+HDFS+config['folder']+' '+target
    print(runid,cmd[-260:],flush=True)
    log=runid+'.log'
    body=remote(147,cmd,data=buf.getvalue(),user=True,log=log,timeout=1300,quiet=True)
    if 'COMPLETED|'+target not in body: raise RuntimeError(log)
    print('Spark build completed',log)
    (OUT/'build.json').write_text(json.dumps(dict(log=log,target=target,raw=config['batch'],engine=sys.argv[1]),indent=2),encoding='utf8')
if __name__=='__main__':
    run()



