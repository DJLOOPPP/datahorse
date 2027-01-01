"""生成项目整体架构图 docs/architecture.png。

用法：D:\\anaconda\\python.exe scripts\\make_architecture.py
"""
from pathlib import Path
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "architecture.png"

for candidate in [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]:
    if os.path.exists(candidate):
        fm.fontManager.addfont(candidate)
plt.rcParams["font.family"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False

TEAL = "#0E9FB4"
TEAL_DARK = "#0A7E90"
TEAL_SOFT = "#D8F0F5"
TEAL_PALE = "#F2F8F9"
TEXT_DARK = "#13212B"
TEXT_MUTED = "#5C6E76"
BG = "#E6EEF0"
BORDER = "#D3E0E3"
CARD = "#FFFFFF"

fig = plt.figure(figsize=(16, 9.5), dpi=170)
fig.patch.set_facecolor(CARD)
ax = fig.add_axes([0, 0, 1, 1])
ax.set_xlim(0, 16)
ax.set_ylim(0, 9.5)
ax.axis("off")

# 标题
ax.text(0.5, 9.02, "Olist 电商经营分析数仓 · 整体架构图", fontsize=23, fontweight="bold", color=TEXT_DARK)
ax.text(0.52, 8.62,
        "从原始 CSV 到 Tableau 六主题看板：业务库 → 明细数仓 → DWS/ADS → 展示库 → 可视化，八个阶段全部脚本可复现",
        fontsize=10.5, color=TEXT_MUTED)

# 主链路底板
ax.add_patch(FancyBboxPatch((0.45, 5.75), 15.3, 2.55, boxstyle="round,pad=0,rounding_size=0.14",
                            fc=TEAL_PALE, ec=BORDER, lw=1.0, zorder=1))

BOX_W, BOX_H = 2.0, 1.75
BOX_Y = 6.30
XS = [0.65 + i * (BOX_W + 0.58) for i in range(6)]
BOXES = [
    ("阶段一 · 数据探查", "data/raw",
     ["9 个原始 CSV", "订单 / 商品 / 支付 / 评价", "客户 / 卖家 / 地理 / 类目"]),
    ("阶段三 · 业务库", "MySQL olist_biz",
     ["biz01（192.168.46.148）", "DataX 批量装载 9 张原始表", "MySQL 5.7 业务库"]),
    ("阶段四 · 明细数仓", "HDFS ODS / DWD",
     ["load_20261227_020058", "ODS + DWD 共 20 张表", "Spark DWD 建模 · Hive olist_dw"]),
    ("阶段五 · 汇总层", "DWS / ADS",
     ["PySpark local[2] 聚合", "9 张 DWS + 8 张 ADS", "Hive olist_dw 登记 17 张"]),
    ("阶段五 · 展示库", "MySQL olist_ads",
     ["8 张 ADS 展示表", "schema.py → load_ads.py", "validate_mysql.py 对账"]),
    ("阶段六 · 可视化", "Tableau 2026.3",
     ["data/tableau 8 张 CSV", "根入口 + 6 主题工作簿", "7 张 2582×1390 截图"]),
]

for i, (pill, title, body) in enumerate(BOXES):
    x = XS[i]
    ax.add_patch(FancyBboxPatch((x, BOX_Y), BOX_W, BOX_H, boxstyle="round,pad=0,rounding_size=0.12",
                                fc=CARD, ec=TEAL, lw=1.4, zorder=2))
    ax.add_patch(plt.Rectangle((x, BOX_Y + BOX_H - 0.10), BOX_W, 0.10, fc=TEAL, ec="none", zorder=3))
    ax.text(x + 0.12, BOX_Y + BOX_H - 0.30, pill, fontsize=8.3, color=TEXT_MUTED, zorder=4)
    ax.text(x + 0.12, BOX_Y + BOX_H - 0.66, title, fontsize=13, fontweight="bold", color=TEXT_DARK, zorder=4)
    for j, line in enumerate(body):
        ax.text(x + 0.12, BOX_Y + 0.80 - j * 0.30, line, fontsize=8.8, color=TEXT_MUTED, zorder=4)
    if i < len(BOXES) - 1:
        ax.add_patch(FancyArrowPatch((x + BOX_W + 0.06, BOX_Y + BOX_H / 2),
                                     (x + BOX_W + 0.52, BOX_Y + BOX_H / 2),
                                     arrowstyle="-|>", mutation_scale=13, lw=1.8,
                                     color=TEAL_DARK, zorder=3))

# 下方面板
PANELS = [
    (0.45, 7.40, "计算与运行环境", [
        ("Windows 本机", "脚本编排 · 工作簿生成 · 校验 · 截图"),
        ("biz01", "MySQL 5.7：olist_biz（原始层）、olist_ads（展示层）"),
        ("hadoop 集群", "HDFS /user/hadoop/olist4 · YARN（端口 8020 / 8088）"),
        ("hadoop03", "Spark 3.0.0（local[2]）· Hive Metastore 9083 · HiveServer2 10000"),
    ]),
    (8.15, 7.60, "质量校验与交付物", [
        ("校验链", "validate_mysql.py → phase6_check.py → phase7_validate.py → run_checks.py（一键）"),
        ("校验证据", "reports/phase5/*.json · phase6/validation.json · phase7/validation.json"),
        ("报告与文档", "reports/index.html 与 phase2–phase8 页面 · docs/*.md · architecture.md"),
        ("可视化截图", "reports/phase6/screenshots/ 7 张（根入口 + 6 主题）"),
    ]),
]
for px, pw, ptitle, rows in PANELS:
    ax.add_patch(FancyBboxPatch((px, 2.80), pw, 2.75, boxstyle="round,pad=0,rounding_size=0.14",
                                fc=CARD, ec=BORDER, lw=1.1, zorder=1))
    ax.add_patch(plt.Rectangle((px, 5.55 - 0.09), pw, 0.09, fc=TEAL, ec="none", zorder=2))
    ax.text(px + 0.22, 5.22, ptitle, fontsize=12.5, fontweight="bold", color=TEAL_DARK, zorder=3)
    for r, (label, content) in enumerate(rows):
        y = 4.72 - r * 0.52
        ax.text(px + 0.22, y, label, fontsize=9.3, fontweight="bold", color=TEXT_DARK, zorder=3)
        ax.text(px + 1.62, y, content, fontsize=9.0, color=TEXT_MUTED, zorder=3)

# 底部链路摘要
ax.text(0.5, 2.28,
        "数据流：data/raw → MySQL olist_biz → HDFS ODS/DWD → DWS/ADS → MySQL olist_ads → data/tableau CSV → Tableau 工作簿",
        fontsize=9.3, color=TEAL_DARK)
ax.text(0.5, 1.90,
        "脚本入口：scripts/phase5_build_ads.py → phase5/schema.py + load_ads.py → build_tableau_data.py → build_tableau_theme_workbooks.py + phase6_make_twb.py",
        fontsize=9.0, color=TEXT_MUTED)

ax.add_patch(plt.Rectangle((0.45, 1.58), 15.3, 0.02, fc=BORDER, ec="none"))
ax.text(0.5, 1.18,
        "默认经营窗口 2017-01 – 2018-08（delivered）；财务对账为全历史全状态；金额单位 R$；指标口径以 docs/metrics.csv 为基线。",
        fontsize=9.2, color=TEXT_MUTED)
ax.text(15.7, 1.18, "源数据：Olist 巴西电商公开数据", fontsize=9.2, color=TEXT_MUTED, ha="right")
ax.text(15.7, 0.60, "生成脚本：scripts/make_architecture.py", fontsize=8.2, color="#93A6AC", ha="right")

OUT.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT, facecolor=fig.get_facecolor())
plt.close(fig)
print("saved", OUT)
