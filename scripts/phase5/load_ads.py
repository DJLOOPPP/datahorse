from pathlib import Path
import csv,subprocess,os,re,sys,json,datetime
ROOT=Path(__file__).resolve().parents[2]; OUT=ROOT/'reports/phase5'; ID=os.environ['OLIST_IDENTITY']
def ssh(sql,log=None):
 args=['ssh','-i',ID,'-o','IdentitiesOnly=yes','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','root@192.168.46.148','/export/server/mysql/bin/mysql --login-path=olist --binary-mode --default-character-set=utf8mb4']
 p=subprocess.run(args,input=sql.encode(),stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=500);t=p.stdout.decode('utf8','replace');
 if log:(OUT/log).write_text(t,encoding='utf8')
 if p.returncode:raise RuntimeError(t)
 return t
def lit(v):
 if v=='':return 'NULL'
 if re.fullmatch(r'-?\d+(\.\d+)?',v):return v
 return 'CONVERT(0x'+v.encode('utf8').hex()+' USING utf8mb4)'
def run():
 schema=(ROOT/'sql/phase5/01_schema.sql').read_text(encoding='utf8'); ssh(schema,'mysql_schema.log')
 tables=['ads_overview_month','ads_category_month','ads_user_month','ads_seller_month','ads_fulfillment_month','ads_payment_month','ads_reconciliation_order','ads_reconciliation_summary'];summary={}
 for t in tables:
  with (OUT/f'{t}.csv').open(encoding='utf-8-sig',newline='') as f:
   r=csv.reader(f);cols=next(r); batches=[];n=0
   for row in r:
    batches.append('('+','.join(lit(v) for v in row)+')');n+=1
    if len(batches)==500:
     ssh('USE olist_ads; INSERT INTO `'+t+'` (`'+'`,`'.join(cols)+'`) VALUES '+','.join(batches)+';\n',f'{t}.log');batches=[]
   if batches:ssh('USE olist_ads; INSERT INTO `'+t+'` (`'+'`,`'.join(cols)+'`) VALUES '+','.join(batches)+';\n',f'{t}.log')
   summary[t]=n; print(t,n,flush=True)
 ssh('USE olist_ads;'+''.join(f'SELECT "{t}",COUNT(*) FROM `{t}`;\n' for t in tables),'mysql_counts.log')
 (OUT/'mysql_ads_load.json').write_text(json.dumps(summary,indent=2),encoding='utf8')
if __name__=='__main__':run()
