"""Smoke-test DataX and Spark with a single aggregate from the phase 3 MySQL database."""
from pathlib import Path
import argparse,subprocess,shlex,json
root=Path(__file__).resolve().parents[1]
out=root/'reports/phase3'
parser=argparse.ArgumentParser()
parser.add_argument('--identity',required=True)
args=parser.parse_args()
ssh=['ssh','-i',args.identity,'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8']
def run(node,command):
    return subprocess.run(ssh+['root@192.168.46.'+node,command],capture_output=True,timeout=210)
q="SELECT COUNT(*),SUM(payment_value) FROM olist_biz.order_payments"
r=run('148','/export/server/mysql/bin/mysql --login-path=olist -BN -e '+shlex.quote(q))
r.check_returncode()
line=r.stdout.decode().strip()
if line!='103886\t16008872.12': raise ValueError(line)
job={'job':{'setting':{'speed':{'channel':1}},'content':[{
 'reader':{'name':'txtfilereader','parameter':{'path':['INPUT_FILE'],'encoding':'UTF-8','column':['*'],'fieldDelimiter':'\t'}},
 'writer':{'name':'streamwriter','parameter':{'print':True,'encoding':'UTF-8'}}}]}}
(out/'datax_sample.json').write_text(json.dumps(job,indent=2),encoding='utf8')
bash="""set -eu
work=$(mktemp -d /tmp/olist-check.XXXXXXXX)
cd "$work"
printf '%s\\n' """+shlex.quote(line)+""" > amount.tsv
sed "s#INPUT_FILE#$work/amount.tsv#g" > test.json <<'JSON'
"""+json.dumps(job)+"""
JSON
python3 /export/server/datax/bin/datax.py -j '-Xms128m -Xmx256m' "$work/test.json"
"""
def check(tag,cmd):
    r=run('147','su - hadoop -c '+shlex.quote(cmd))
    text=(r.stdout+r.stderr).decode('utf8','replace')
    (out/(tag+'.log')).write_text(text,encoding='utf8')
    print(tag,r.returncode,text[-550:],flush=True)
    return r.returncode==0 and '16008872.12' in text and '103886' in text
datax=check('datax',bash)
spark=check('spark',"""set -eu
work=$(mktemp -d /tmp/olist-spark.XXXXXXXX)
cd "$work"
printf '%s\\n' """+shlex.quote(line)+""" > amount.tsv
export SPARK_DIST_CLASSPATH="$(hadoop classpath)"
spark-submit --master 'local[1]' --driver-memory 512m --conf spark.ui.enabled=false --class org.apache.spark.examples.JavaWordCount /bigdata/server/spark/examples/jars/spark-examples_2.12-3.0.0.jar "file://$work/amount.tsv"
""")
if not (datax and spark): raise RuntimeError((datax,spark))
