"""Build the offline review page from the design documents and reference results."""
from pathlib import Path
import csv,json,html
import markdown
from bs4 import BeautifulSoup
ROOT=Path(__file__).resolve().parents[1]
out=ROOT/'reports/phase2'
docs=ROOT/'docs'
def loadcsv(path):
    with path.open(encoding='utf-8-sig',newline='') as f:
        rows=list(csv.reader(f))
    assert all(len(r)==len(rows[0]) for r in rows)
    return rows
def render(t):
    return markdown.markdown(t,extensions=['tables','fenced_code'])
def doc(n):
    return (docs/n).read_text(encoding='utf8')
def table(rows):
    def tr(row,cell):
        return '<tr>'+''.join(f'<{cell}>{html.escape(x)}</{cell}>' for x in row)+'</tr>'
    return '<div class="scroll"><table><thead>'+tr(rows[0],'th')+'</thead><tbody>'+''.join(tr(row,'td') for row in rows[1:])+'</tbody></table></div>'
m=loadcsv(docs/'metrics.csv')
b=loadcsv(docs/'bus_matrix.csv')
assert [row[0] for row in m[1:]]==[f'K{x:02}' for x in range(1,48)]
assert len(b)==11
preview=json.loads((out/'preview.json').read_text(encoding='utf8'))
audit=json.loads((out/'audit.json').read_text(encoding='utf8'))
ref=loadcsv(out/'reference.csv')
w=dict(zip(ref[0],ref[2]))
def n(k):return int(w[k])
assert n('orders')==96211 and n('buyers')==93104 and n('goods_cents')==1318102713
assert n('single')+n('multi')==n('orders') and n('ontime')==89672
assert audit['payments_cents']==1600887212
def bar(name,v,base,label):
    return f'<div class="row"><span title="{html.escape(name)}">{name}</span><div class="track"><i style="width:{100*v/base:.4f}%"></i></div><strong>{label}</strong></div>'
def chart(key):
    data=preview[key]
    if key=='monthly':
        return '<div class="trend">'+''.join(f'<div title="{k} · R$ {v:,.2f}"><i style="height:{v*87/max(data.values())}%"></i><small>{k[2:].replace("-","/") if idx%3==0 else ""}</small></div>' for idx,(k,v) in enumerate(data.items()))+'</div>'
    if key=='delay':
        return ''.join(bar(k,v['mean'],5,f"{v['mean']:.2f} · {v['count']:,} 份") for k,v in data.items())
    return ''.join(bar(k,v,max(data.values()),f'{v:,} 人' if key=='frequency' else f'{v:,.2f}') for k,v in data.items())
cards=[
 ('经营总览','月度签收商品额 · R$',f"R$ {n('goods_cents')/100:,.2f}",'96,211 单 · 93,104 位买家','最高月份为 2017 年 11 月。将鼠标悬停到柱上可看金额。'),
 ('商品与类目','销售额前六类目 · R$','109,880 件','1,535 件未分类','保留源类目名以便查验，未分类商品也计入平台总额。'),
 ('用户与复购','用户下单频次 · 人',f"{n('repeat')/n('buyers'):.2%}",'2,789 位买家在期内至少两单','超过九成买家在期内只有一单，复购率须与样本量一起看。'),
 ('商家绩效','签收商品额前五商家 · R$','2,945 家','1,272 笔订单涉及多商家','销售额按商品归属。商家服务评估只使用单商家订单。悬停可见完整 ID。'),
 ('履约与评价','平均评分（满分 5 分） · 评分样本数',f"{n('ontime')/n('eligible'):.2%}",'89,672 / 96,203 笔有效订单准时','迟到越久的分组平均评分越低。这一关联不能单独证明因果。'),
 ('支付对账','各支付方式记录金额 · R$','1,352 单待核','全历史 99,441 单 · 全部订单状态','缺商品 775 单、缺支付 1 单、金额不同 576 单。退款信息尚不可用。')]
spec=doc('dashboards.md').split('## ')
assert len(spec)==8
body=''
for idx,(name,label,value,desc,comment) in enumerate(cards,1):
    period='全历史 · 全状态' if idx==6 else '2017.01 — 2018.08 · 签收状态'
    key=['monthly','category','frequency','seller','delay','pay'][idx-1]
    body+=f"""<section id="d{idx}"><header><h2>0{idx}　{name}</h2><small>{period}</small></header>
    <div class="split"><aside><b>{value}</b><span>{desc}</span><p>{comment}</p></aside>
    <article><h3>{label}</h3>{chart(key)}</article></div>
    <details><summary>查看 Tableau 布局、交互与验收条件</summary>{render(spec[idx+1].split(chr(10),1)[1])}</details></section>"""
links=''.join(f'<a href="#d{idx}">{name}</a>' for idx,(name,*_) in enumerate(cards,1))
page="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Olist · 经营分析设计评审</title>
<style>
*{box-sizing:border-box}body{background:#eff3f6;color:#152f42;font:15px/1.72 "Microsoft YaHei",sans-serif;margin:0}main,.wrap{width:min(1140px,94%);margin:auto}
.hero{background:#102f43;color:white;padding:35px 0 28px}.hero small{color:#8fe2d2;letter-spacing:2px}h1{font-size:30px;line-height:1.4}h2{font-size:21px;margin:10px 0}h3{font-size:14px;margin:0 0 10px}a{color:#0b6b68;text-decoration:none}a:hover{text-decoration:underline}
nav{background:white;padding:12px 0;border-bottom:1px solid #ccd9e1;position:sticky;top:0;z-index:2}nav .wrap{display:flex;gap:8px 24px;flex-wrap:wrap}
section{padding:24px 30px;background:white;border-radius:14px;box-shadow:0 3px 12px #19374d09;scroll-margin-top:76px;margin:20px 0}
header{display:flex;justify-content:space-between;align-items:center;border-bottom:1px solid #deebef;margin-bottom:22px;flex-wrap:wrap}small,aside p{color:#526a79}
.split{display:grid;grid-template-columns:32% 1fr;gap:5%;align-items:center;margin-bottom:22px}aside{background:#f1f8f7;padding:20px;border-radius:10px}b{display:block;font-size:clamp(21px,2vw,29px);color:#076d63}aside p{font-size:13px;margin-bottom:0}
article{min-width:0}.row{display:grid;grid-template-columns:minmax(60px,30%) 1fr 130px;gap:12px;align-items:center;margin:6px 0;font-size:13px}.row span{white-space:nowrap;text-overflow:ellipsis;overflow:hidden}strong{text-align:right;font-variant-numeric:tabular-nums}.track{background:#eef3f6}i{display:block;background:#13877c;height:12px;border-radius:2px}#d5 .row:nth-child(n+3) i,#d6 i{background:#ba6529}
.trend{display:flex;height:148px;gap:1%;align-items:end}.trend div{width:4%;height:100%;display:flex;flex-direction:column;justify-content:end}.trend i:hover{background:#dd823b}.trend small{height:20px;font-size:11px;white-space:nowrap}
summary{cursor:pointer;color:#0b6b68;font-weight:bold}details{border-top:1px solid #e4ecef;padding-top:14px}.scroll,pre,#req{overflow:auto}table{border-collapse:collapse;width:100%;font-size:13px}td,th{padding:9px 12px;text-align:left;border-bottom:1px solid #dae5eb}th{background:#173b50;color:white;white-space:nowrap}td{min-width:78px}#dict td:nth-child(n+3):nth-child(-n+6){min-width:150px}#bus td{white-space:nowrap}tr:nth-child(even){background:#f5f8fa}input{padding:10px;border:1px solid #abc1cb;border-radius:6px;width:min(100%,400px);margin-bottom:14px}
@media(max-width:800px){.split{display:block}article{margin-top:16px}section{padding:16px}nav{position:static}.row{grid-template-columns:26% 1fr 108px;gap:6px;font-size:12px}h1{font-size:24px}}
@media print{nav,input{display:none}section{break-inside:avoid}.scroll{overflow:visible}*{print-color-adjust:exact}}
</style><body><div class="hero"><div class="wrap"><small>OLIST　 /　 02　 /　 方案评审</small><h1>电商经营分析 · 六张看板设计</h1>每页选取一张真实数据样图。下方可展开交互设计与验收标准。当前为离线预览，尚未连接 Tableau。</div></div>"""
page+='<nav><div class="wrap">'+links+'<a href="#req">业务需求</a><a href="#dict">指标检索</a><a href="#bus">总线矩阵</a></div></nav><main>'+body
page+='<section id="req">'+render(doc('requirements.md'))+render('## '+spec[1])+'</section>'
page+='<section id="dict"><h2>指标字典 · 47 项</h2><p>D 指最终状态为 delivered 的订单。items、payments、reviews 分别为 order_items、order_payments、order_reviews。sim 为规划中的独立模拟情景。</p><input id="q" placeholder="输入编号、看板或关键词，如 准时" aria-label="筛选指标">　<a href="../../docs/metrics.csv">下载 CSV</a>'+table(m)+'</section>'
page+='<section id="bus"><h2>总线矩阵 · 10 项业务过程</h2><p>“是”表示可直接关联，“单商家”表示仅支持单商家订单，“—”表示不直接关联。可左右滚动。</p>'+table(b)+'</section>'
page+='''<section><a href="reference.csv">分月验收数据</a>　<a href="audit.json">全量对账</a>　<a href="../../docs/dashboards.md">看板设计文档</a>　<a href="../index.html">第一阶段报告</a>　<a href="#">返回顶部</a></section></main>
<script>document.getElementById('q').addEventListener('input',e=>{for(const r of document.querySelectorAll('#dict tbody tr'))r.hidden=!r.textContent.toLowerCase().includes(e.target.value.trim().toLowerCase())})</script></body></html>'''
soup=BeautifulSoup(page,'html.parser')
assert len(soup.select('details'))==6 and len(soup.select('#dict tbody tr'))==47
for a in soup.find_all('a',href=True):
    addr=a['href']
    if addr.startswith('#'):
        assert len(addr)==1 or soup.find(id=addr[1:])
    elif not addr.startswith('https:'):
        assert (out/addr).is_file(),addr
(out/'index.html').write_text(page,encoding='utf8')
print('OK: 6 previews, 47 metrics, 10 processes, links checked')
