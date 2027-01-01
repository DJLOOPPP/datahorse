from pathlib import Path
import json, html, csv
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/phase5"
checks = json.loads((OUT / "checks.json").read_text(encoding="utf-8"))
marts = json.loads((OUT / "marts_counts.json").read_text(encoding="utf-8"))
mysql_load = json.loads((OUT / "mysql_ads_load.json").read_text(encoding="utf-8"))

rows = []
for p in sorted(OUT.glob("ads_*.csv")):
    rows.append((p.stem, sum(1 for _ in p.open(encoding="utf-8-sig")) - 1, p.stat().st_size))
assert len(rows) == 8
cards = [
    ("商品成交额", f"R$ {checks['overview_goods_cents']/100:,.2f}"),
    ("成交订单", f"{checks['overview_orders']:,}"),
    ("成交买家（去重）", f"{checks['overview_buyers']:,}"),
    ("准时订单", f"{checks['fulfillment_ontime']:,}"),
    ("对账一致", f"{checks['recon_match']:,}"),
    ("全窗口复购买家", f"{checks['period_repeat_buyers_full_window']:,}"),
]
cardhtml = "".join(f"<article><small>{k}</small><b>{v}</b></article>" for k, v in cards)

table_rows = []
for stem, count, size in rows:
    ads_key = stem.replace("ads_", "", 1)
    ads_key_full = "ads_" + ads_key
    dws_key = "dws_" + ads_key
    match = marts["ads"].get(ads_key_full) == count and mysql_load.get(ads_key_full) == count
    label = "一致（CSV = Hive ADS = MySQL 导入行数）" if match else "不一致"
    table_rows.append(f"<tr><td>{stem}</td><td>{count:,}</td><td>{size:,}</td><td>{label}</td></tr>")
table = "".join(table_rows)
monthly = list(csv.DictReader((OUT / "ads_overview_month.csv").open(encoding="utf-8-sig")))
mx = max(float(x["goods_amount"]) for x in monthly)
bars = "".join(
    f'<div title="{x["order_month"]}  R$ {float(x["goods_amount"]):,.2f}">'
    f'<i style="height:{float(x["goods_amount"])/mx*100:.2f}%"></i><small>{x["order_month"][2:]}</small></div>'
    for x in monthly
)
page = f'''<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Olist · ADS 报表库</title><style>
body{{margin:0;background:#eef3f5;color:#17364b;font:15px/1.7 "Microsoft YaHei",sans-serif}}
main{{max-width:1100px;width:94%;margin:30px auto}}
header,section,article{{background:#fff;border-radius:14px;padding:24px}}
header{{background:#103247;color:#fff}}
header small{{color:#9de3d4;letter-spacing:3px}}h1{{font-size:28px}}
section{{margin:16px 0}}
.cards{{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:12px;margin:16px 0}}
.cards article{{border-top:4px solid #0b8379}}b{{display:block;color:#077368;font-size:24px}}
small{{color:#5d7582}}table{{border-collapse:collapse;width:100%}}
th,td{{padding:8px;text-align:left;border-bottom:1px solid #dce6ea}}th{{background:#edf4f6}}
a{{color:#087168;margin-right:18px}}
.trend{{display:flex;height:180px;gap:1%;align-items:end;border-bottom:1px solid #adc3c9;padding-top:15px}}
.trend div{{width:5%;height:100%;display:flex;flex-direction:column;justify-content:end;align-items:center}}
.trend i{{display:block;width:100%;background:#16877d;border-radius:3px 3px 0 0}}
.trend small{{font-size:10px;transform:rotate(-55deg);margin-top:10px}}
</style><main><header><small>OLIST / 05 / ADS</small><h1>经营分析报表库</h1>Hive DWS/ADS → MySQL `olist_ads` → Tableau 数据层</header>
<div class="cards">{cardhtml}</div>
<section><h2>月度商品额</h2><div class="trend">{bars}</div></section>
<section><h2>八张主题表</h2><table><tr><th>表</th><th>行数</th><th>CSV 字节数</th><th>验收</th></tr>{table}</table></section>
<section><h2>连接和下一步</h2><p>生产连接参数与口径说明见 <a href="../../docs/tableau.md">Tableau 数据接口说明</a>。计算结果来自第四阶段 Parquet 快照，默认窗口为 2017-01 至 2018-08、最终状态 delivered。</p>
<p>核心对账为 98,089 笔一致、576 笔金额不同、775 笔缺商品、1 笔缺支付。金额差异没有被标记为退款。</p>
<a href="../phase4/index.html">第四阶段验收</a><a href="../phase6/index.html">第六阶段工作簿</a><a href="ads_overview_month.csv">CSV 数据</a><a href="checks.json">校验结果</a></section></main></html>'''
assert len(BeautifulSoup(page, "html.parser").select("tr")) == 9
(OUT / "index.html").write_text(page, encoding="utf8")
print("PASS", len(rows), "ADS tables", sum(r for _, r, _ in rows), "rows")
