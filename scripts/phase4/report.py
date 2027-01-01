from lab import ROOT,OUT
import json,html,csv
import markdown
from bs4 import BeautifulSoup
def text(f):return (OUT/f).read_text(encoding='utf8')
v=json.loads(text('validation.json'))
src=json.loads(text('extract.json'))
b=v['build']
sample=json.loads(text('sample.json'))
assert sample['sample_equal']
assert '32e4fa9bb468884309b58b9348de70c3\t2\t2\t144.14\t144.14\tMATCH' in text('hive_check.log')
tbl=v['tables']
tests=v['tests']
cards=[('同步记录',f"{sum(src['tables'].values()):,}"),('Hive 外部表',len(tbl)),('物理分区',sum(x['partitions'] for x in tbl.values())),('逐单比对',f"{v['details_compared']:,}")]
stats=''.join(f'<article>{k}<b>{n}</b></article>' for k,n in cards)
desc={'dim_date':'自然日','dim_product':'商品','dim_seller':'商家','dim_customer':'客户记录','dim_zip':'州 × 邮编','dwd_order':'一张订单','dwd_order_item':'订单 × 商品序号','dwd_review':'评价原始记录','dwd_payment':'订单 × 支付序号','dwd_reconciliation':'每单一次核对','dwd_fulfillment':'订单履约快照'}
sections=''
for layer,title in [('ods','01　ODS · 业务源表'),('dim','02　DIM · 公共维度'),('dwd','03　DWD · 明细事实')]:
    body=''
    for k,d in tbl.items():
        if not k.startswith(layer):continue
        if layer=='ods':
            link=src['batch']+'_'+k[4:]+'.log'
            note=f'<a href="{link}">DataX 日志</a>'
        else:note=desc[k]
        body+=f"<tr><td>{k}</td><td>{d['rows']:,}</td><td>{d['partitions']}</td><td>{note}</td></tr>"
    sections+='<section><h2>'+title+'</h2><table><tr><th>物理表</th><th>记录数</th><th>分区数</th><th>证据或粒度</th></tr>'+body+'</table></section>'
links=''.join(f'<a href="{file}">{label}</a>' for file,label in [
('order_details.csv','99,441 笔订单明细 CSV'),('parquet_files.csv','Parquet 文件清单'),('backup.json','本地全量复核'),('time_check.json','订单时间比对'),('replicas.log','三副本检查'),('yarn_final.log','YARN 最终状态'),('validation.json','核验结果'),('sample.json','百单试跑'),('extract.json','抽取批次'),(b['log'],'Spark 日志'),('hive_check.log','Hive 回读'),('../../sql/phase4/ods.sql','ODS 转换'),('../../sql/phase4/model.sql','维度与事实 SQL'),('../../sql/phase4/hive.sql','Hive 建表与分区'),('../../sql/phase4/audit.sql','验收 SQL'),('../phase3/index.html','第三阶段基准')])
s=tests['sales.ALL']
a=tests['audit']
guide=markdown.markdown((ROOT/'docs/phase4.md').read_text(encoding='utf8'),extensions=['tables','fenced_code'])
page=f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olist · 第四阶段验收</title>
<style>body{{margin:0;background:#eff3f5;color:#18374b;font:15px/1.75 'Microsoft YaHei',sans-serif}}main{{width:min(1110px,94%);margin:28px auto}}header,section,article{{border-radius:15px;background:white;padding:24px;overflow:auto}}header{{background:#103044;color:#fff}}header small{{letter-spacing:3px;color:#94e3d4}}section{{margin:16px 0}}h1,h2{{margin:6px 0 14px}}h1{{font-size:26px}}h2{{font-size:20px}}.stats{{display:grid;grid-template-columns:repeat(auto-fit,minmax(205px,1fr));gap:14px;margin:16px 0}}b{{display:block;font-size:29px;color:#087568}}table{{border-collapse:collapse;width:100%}}th,td{{padding:8px 12px;text-align:left;border-bottom:1px solid #dbe4e9}}th{{color:#496579;background:#eef4f6}}td:first-child{{width:42%}}a{{color:#00685f;display:inline-block;margin:3px 15px 3px 0}}.case{{padding:15px;background:#e6f6f1;border-left:4px solid #008570;margin:14px 0}}summary{{cursor:pointer;font-weight:bold}}pre{{overflow:auto}}code{{overflow-wrap:anywhere}}</style>
<main><header><small>OLIST　/　04　/　离线数仓验收</small><h1>MySQL → DataX → HDFS → Spark SQL → Hive</h1>{b['application']}　·　{b['engine']}　·　olist_dw</header>
<div class="stats">{stats}</div>
<section><h2>订单核对</h2>全历史 {a[0]:,} 单，金额一致 {a[3]:,} 单。缺商品 {a[1]} 单、缺支付 {a[2]} 单、两侧金额不同 {a[4]} 单。异常数量与源库一致，保留差异供后续处理。
<div class="case">实际订单 32e4fa9b…　｜　2 件商品 × 2 笔支付<br>商品含运费 R$ 144.14　·　支付 R$ 144.14　·　Hive 回读 MATCH。先分别按单求和，避免直接连接产生 4 行而翻倍。</div>
<h2>经营基准</h2>2017 年 1 月至 2018 年 8 月下单且最终已签收，{s[0]:,} 笔，商品额 R$ {s[1]/100:,.2f}，有效履约 {s[6]:,} 笔，准时 {s[7]:,} 笔。20 个单月和整体窗口的 8 项指标均与 MySQL 相符。<p>核验覆盖全部源字段空值数、业务键、订单金额和评分分组。本地副本已对比 99,441 笔订单的状态、金额和五个时间字段、99,224 条评价的标题与正文。Hive 通过抽样回读核对时间、金额和分区。这里展示历史全量结果，不含模拟退款。</p></section>
{sections}<section><h2>原始证据与脚本</h2>{links}</section><section><details><summary>运行手册与排障记录</summary>{guide}</details></section></main></html>"""
for a in BeautifulSoup(page,'html.parser').find_all('a'):assert (OUT/a['href']).is_file()
(OUT/'index.html').write_text(page,encoding='utf8')
print('Validated all report links')


