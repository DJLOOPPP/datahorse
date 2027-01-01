"""Register the validated HDFS version as external Hive tables and verify with Beeline."""
from lab import ROOT,OUT,remote
import sys,json,shlex
SQL=ROOT/'sql/phase4'
def beeline(sql,name):
    cmd="""set -eu
umask 077
f=$(mktemp /tmp/olist4.XXXXXXXX.sql)
trap 'rm -f -- "$f"' EXIT
cat > "$f"
beeline -u jdbc:hive2://hadoop03:10000/default -n hadoop --silent=true --showHeader=false --outputformat=tsv2 --force=false -f "$f"
"""
    return remote(147,cmd,data=sql.encode(),user=True,log=name)
def main():
    info=json.loads((OUT/'validation.json').read_text())
    ddl=(SQL/'hive.sql').read_text(encoding='utf8')
    if ddl.count(info['build']['target']+'/')!=20:raise ValueError('Unexpected build')
    if sys.argv[1]=='publish':
        beeline(ddl,'publish.log')
    text=beeline((SQL/'hive_check.sql').read_text(encoding='utf8'),'hive_check.log')
    lines=text.splitlines()
    assert all(name in lines for name in info['tables'])
    assert sum(s.startswith('order_month=') for s in lines)==info['tables']['dwd_order']['partitions']
    assert 'e481f51cbdc54678b7cc49136f2d6af7\t2017-10-02 10:56:33' in text
    assert '32e4fa9bb468884309b58b9348de70c3\t2\t2\t144.14\t144.14\tMATCH' in lines
    assert 'e481f51cbdc54678b7cc49136f2d6af7\t2017-10-02\t-8\t1' in lines
    assert '20171002\t2017-10' in lines
    print('PASS: Hive metadata, partitions, timestamp, amount, delivery and date')
if __name__=='__main__':main()
