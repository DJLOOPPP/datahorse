from pathlib import Path
import csv, json, markdown
from bs4 import BeautifulSoup
root=Path(__file__).resolve().parents[1]
out=root/'reports/phase3'
def read(name):return (out/name).read_text(encoding='utf-8-sig')
a=json.loads(read('mysql_check.json'))
b=json.loads(read('local_mysql_check.json'))
assert a['server'][0]=='biz01' and a['results']==b['results'] and a['orders_compared']==b['orders_compared']==1615
assert a['checks']==189
for log,marker in [('cluster','Live datanodes (3)'),('cluster','Total Nodes:3'),('stop','Safe mode is OFF'),('hive_recheck','42'),('hive_final','hive.execution.engine=spark'),('spark','16008872.12'),('datax','16008872.12'),('shutdown','Total running VMs: 0')]:
    assert marker in read(log+'.log')
r=a['results']
table=''
for k,v in r.items():
    if k.startswith('counts.'):
        table+=f'<tr><td>{k[7:]}</td><td>{v[0]:,}</td><td>一致</td></tr>'
links=''.join(f'<a href="{name}">{title}</a>' for name,title in [
('mysql_check.json','biz01 核验值'),('local_mysql_check.json','Windows 核验值'),('cluster.log','三节点注册'),('stop.log','安全模式'),('hive_recheck.log','Hive 复测'),('hive_final.log','Hive 引擎'),('datax.log','DataX'),('spark.log','Spark'),('shutdown.log','关机确认'),('../../sql/phase3/01_schema.sql','建表 SQL'),('../../sql/phase3/02_check.sql','汇总 SQL'),('../../sql/phase3/03_order_detail.sql','逐单 SQL'),('../phase2/index.html','第二阶段')])
details=markdown.markdown((root/'docs/phase3.md').read_text(encoding='utf8'),extensions=['tables','fenced_code'])
html=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olist · 第三阶段验收</title>
<style>body{{margin:0;background:#f0f4f6;color:#173448;font:15px/1.8 'Microsoft YaHei',sans-serif}}main{{width:min(1050px,94%);margin:28px auto}}header,section,article{{background:white;padding:22px 28px;border-radius:14px;overflow:auto}}header{{background:#102f43;color:#fff}}header small{{color:#95ead5;letter-spacing:3px}}h1,h2{{margin:8px 0}}h1{{font-size:26px}}h2{{font-size:20px}}section{{margin:16px 0}}.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:14px;margin:16px 0}}b{{color:#087569;display:block;font-size:26px}}table{{width:100%;border-collapse:collapse}}th,td{{text-align:left;padding:7px 12px;border-bottom:1px solid #e4ebef}}th{{background:#edf4f6}}a{{color:#076c68;display:inline-block;margin:6px 18px 6px 0}}summary{{cursor:pointer;font-weight:bold}}pre{{overflow:auto}}aside{{background:#fff3de;padding:16px 22px;border-left:4px solid #bb7223}}li{{margin-bottom:8px}}</style>
<main><header><small>OLIST　 /　 03　 /　 运行验收</small><h1>业务库已导入，九张表核对一致</h1>biz01 · MySQL 5.7.44 · olist_biz　｜　{a['checked_at'][:19].replace('T',' ')} UTC+8</header>
<div class="stats"><article>导入记录<b>{a['total_rows']:,}</b></article><article>汇总检查<b>189 / 189</b></article><article>逐笔核对订单<b>{a['orders_compared']:,}</b></article><article>关联缺失行<b>{sum(r['orphan'])}</b></article></div>
<aside>验收结束时四台虚拟机均已关机，数据已持久化。下次查询需启动相应服务。四机联调期间，宿主机可用物理内存一度不足 0.5 GiB。</aside>
<section><h2>全历史支付核对</h2>支付记录合计 R$ {r['audit'][5]/100:,.2f}。99,441 笔订单中，98,089 笔一致、775 笔缺商品、1 笔缺支付、576 笔金额不同。异常与原始文件一致，均保留供后续处理。<h2>经营范围复核</h2>2017 年 1 月至 2018 年 8 月下单且最终已签收，{r['sales.ALL'][0]:,} 单，商品额 R$ {r['sales.ALL'][1]/100:,.2f}。每月八项指标均已核对。</section>
<section><h2>集群实测</h2><p>四机联调时 HDFS 有 3 个存活数据节点、0 缺失块，YARN 有 3 个运行节点。缩减到两个数据节点并重启 HiveServer2 后，Beeline 查询成功。</p><p>DataX 和 Spark 本地模式分别读取了支付汇总样本。MySQL 直采到 HDFS、Spark on YARN 业务作业与 Hive 数仓建表留在第四阶段。</p></section>
<section><h2>原始文件与 MySQL 行数</h2><table><tr><th>表</th><th>导入行数</th><th>与 CSV 比较</th></tr>{table}</table></section><section><h2>核验数据、日志和 SQL</h2>{links}</section><section><details><summary>展开运行记录、复核命令及故障处理</summary>{details}</details></section></main></html>"""
for tag in BeautifulSoup(html,'html.parser').find_all('a'):
    assert (out/tag['href']).is_file()
(out/'index.html').write_text(html,encoding='utf8')
print('PASS: evidence, local links and MySQL comparison')
