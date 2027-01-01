"""Operational checks for this lab. Start services only on nodes already booted by the operator."""
from lab import remote,OUT
import time,sys,json
def online(node):
    for i in range(15):
        try:
            remote(node,'hostname; free -m')
            return
        except RuntimeError as e:
            if 'exit 255' not in str(e):raise
            time.sleep(5)
    raise RuntimeError('Guest unavailable')
if sys.argv[1]=='stop-yarn':
    app=json.loads((OUT/'validation.json').read_text())['build']['application']
    body=remote(145,'source /etc/profile; cd /bigdata/server/hadoop/bin; ./yarn application -status '+app+'; ./yarn application -list',log='yarn_final.log')
    if 'SUCCEEDED' not in body or ']):0' not in body: raise RuntimeError('Review active applications')
    remote(147,'source /etc/profile; /bigdata/server/hadoop/bin/yarn --daemon stop nodemanager')
    remote(145,'source /etc/profile; cd /bigdata/server/hadoop/bin; ./yarn --daemon stop nodemanager && ./yarn --daemon stop resourcemanager')
elif sys.argv[1]=='replicate':
    online(146)
    remote(146,'source /etc/profile; /bigdata/server/hadoop/bin/hdfs --daemon start datanode')
    for i in range(24):
        time.sleep(6)
        body=remote(145,'source /etc/profile; /bigdata/server/hadoop/bin/hdfs dfsadmin -report | head -22',quiet=True,log='replicas.log')
        if 'Live datanodes (3)' in body and 'Under replicated blocks: 0' in body and 'Missing blocks: 0' in body:
            print(body)
            break
    else:raise RuntimeError('Replication incomplete')
elif sys.argv[1]=='hive':
    online(148)
    remote(148,'for i in {1..20}; do /export/server/mysql/bin/mysql --login-path=olist -BN -e "select count(*) from olist_biz.orders" && exit 0; sleep 4; done; exit 1')
    remote(147,'systemctl start hive-metastore; sleep 6; systemctl start hive-server2; for i in {1..36}; do ss -lnt | grep ":10000 " && exit 0; sleep 4; done; exit 1',log='hive_ready.log')
