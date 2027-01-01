"""Transport for the four existing lab VMs. No passwords passed on process command lines."""
import subprocess,os,shlex,sys,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'reports/phase4'
OUT.mkdir(exist_ok=True,parents=True)
def remote(node,cmd,data=None,user=False,timeout=900,log=None,quiet=False):
    if user: cmd='su - hadoop -c '+shlex.quote(cmd)
    args=['ssh','-i',os.environ['OLIST_IDENTITY'],'-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=8','-o','ServerAliveInterval=15','root@192.168.46.'+str(node),cmd]
    p=subprocess.run(args,input=data,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    t=p.stdout.decode('utf8','replace')
    if log: (OUT/log).write_text(t,encoding='utf8')
    if not quiet: print(t[-1400:],flush=True)
    if p.returncode: raise RuntimeError(f'node {node} exit {p.returncode}, log {log}')
    return t
if __name__=='__main__':
    for n in [148,145,147]:
        for tries in range(6):
            try:
                remote(n,'hostname; free -m; df -h /; source /etc/profile; jps; '+{
                148:'/export/server/mysql/bin/mysql --login-path=olist -BN -e "SELECT VERSION(),COUNT(*) FROM olist_biz.orders"',
                145:'H=/bigdata/server/hadoop/bin/hdfs; $H getconf -confKey dfs.replication; $H --daemon start namenode && $H --daemon start datanode',
                147:'ls /export/server/datax/plugin/writer/hdfswriter/libs | grep -E "hadoop|guava"; /bigdata/server/hadoop/bin/hdfs --daemon start datanode'
                }[n],log=f'boot{n}.log')
                break
            except RuntimeError as e:
                if 'exit 255' not in str(e) or tries==5: raise
                time.sleep(6)
    remote(145,'source /etc/profile; H=/bigdata/server/hadoop/bin/hdfs; timeout 80 $H dfsadmin -safemode wait && $H dfsadmin -report | head -22; $H dfs -ls -d /user/hadoop /tmp; $H getconf -confKey dfs.permissions.enabled',log='hdfs.log')
    remote(147,'source /etc/profile; echo "$HADOOP_CONF_DIR"; which javac; ls /bigdata/server/spark/jars | grep -E "scala-library|hive-exec|hadoop"; hdfs dfs -ls /user/hadoop | head; ls /export/server/datax/plugin/writer/hdfswriter',user=True,log='env.log')
