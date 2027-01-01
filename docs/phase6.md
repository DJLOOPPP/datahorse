# 第六阶段｜Tableau 可复现看板

## 阶段目标

把阶段五产生的真实 ADS 数据整理成 Tableau 可复现的数据层，并生成可直接打开的工作簿（一个汇总入口 + 四个业务工作簿），不再使用任何桥接 `.tab` 文件。

## 当前交付

- [Olist-Commerce-DW.twb](../reports/phase6/Olist-Commerce-DW.twb)（Tableau Desktop 2026.3）：6 个数据源、42 个工作表、6 个仪表板，数据源为 `data/tableau` 下 6 张经营主题 CSV（相对目录 `../../data/tableau`）。
- 四个业务工作簿位于 `reports/phase6/workbooks/`，按业务流程合并主题：`Olist-Commerce-DW_overview.twb`（经营总览，1 数据源 / 7 工作表 / 1 仪表板）、`Olist-Commerce-DW_commercial.twb`（商品类目 + 商家绩效，2 数据源 / 14 工作表 / 2 仪表板）、`Olist-Commerce-DW_customer.twb`（用户复购 + 支付结构，2 数据源 / 14 工作表 / 2 仪表板）、`Olist-Commerce-DW_fulfillment.twb`（物流履约，1 数据源 / 7 工作表 / 1 仪表板）。每个主题仍是 7 个工作表（4 个 KPI 卡 + 3 个图表），数据源为 `data/tableau` 下对应 CSV（相对目录 `../../../data/tableau`）：
  - 经营总览：KPI 卡（商品成交额、成交订单、月度买家合计、客单价（加权））；月度商品成交额、月度订单量、月度客单价；仪表板“经营总览”。
  - 商品类目：KPI 卡（商品成交额、类目数、头部类目成交额、覆盖月数）；类目成交额排名、类目贡献率排名（计算字段 `类目贡献率（全期）`）、类目月度明细（点阵图，展示成交额 Top12 类目 × 20 个月）；仪表板“商品类目”。
  - 用户复购：KPI 卡（月度复购买家合计、回流买家合计、全窗口复购买家、去重买家数）；月度复购买家、首购群成交额、首购群订单量；仪表板“用户复购”。
  - 商家绩效：KPI 卡（商家数、商家准时率、商家平均评分、商品成交额）；商家成交额排名（`商家短ID`=LEFT(seller_id,8)，Top10）、商家准时率排名（加权）、商家月度成交额；仪表板“商家绩效”。
  - 物流履约：KPI 卡（覆盖州数、履约准时率、平均配送天数、物流平均评分）；各州准时率排名、各州平均配送天数、履约月度准时率（加权）；仪表板“物流履约”。
  - 支付结构：KPI 卡（支付金额、支付笔数、平均单笔支付、支付方式数）；支付方式金额、月度支付金额、支付方式笔数；仪表板“支付结构”。
- Tableau 数据层 `data/tableau/` 由 `scripts/build_tableau_data.py` 从 `reports/phase5/ads_*.csv` 生成：8 张 CSV（UTF-8 无 BOM，增加 `order_month_date`）、`tableau_sources.csv`、`tableau_data_dictionary.csv`（87 行完整字段）、`validation.json`。
- 生成脚本：`scripts/build_tableau_data.py`、`scripts/build_tableau_theme_workbooks.py`、`scripts/phase6_make_twb.py`；结构校验 `scripts/phase6_check.py`。
- 无桥接文件：`perf_gantt.tab`、`Olist-Commerce-DW_business.twb`、`.tab` 等旧产物已删除；早期手写 XML 仅保留在 `reports/phase6/archive/`。
- 版式风格参考 `viz_.pdf`（2026-12-27 美化，2026-12-28 加强对比）：高对比青绿（主色 #0E9FB4 / 深青绿 #0A7E90）标题条与柱形主色、浅青药丸说明条（#D8F0F5）、浅灰蓝页面底（#E6EEF0）上的白色 KPI/图表卡片、近黑文字（#13212B）、面积图浅青（#7FD5E0）与柱形深青同屏对比；卡片无边框；底部口径与数据源脚注；字体 Microsoft YaHei。

## 复现流程

```powershell
D:\anaconda\python.exe scripts\build_tableau_data.py        # 生成 8 张 CSV + 字典 + 校验
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py  # 4 个业务工作簿 + manifest.csv
D:\anaconda\python.exe scripts\phase6_make_twb.py            # 汇总入口 Olist-Commerce-DW.twb
D:\anaconda\python.exe scripts\phase6_check.py               # 结构/数据源/行数校验 → validation.json
```

1. 打开 `reports/phase6/Olist-Commerce-DW.twb`（Tableau Desktop 2026.3）。
2. 默认进入“经营总览”仪表板；底部标签栏可切换六个仪表板与 42 个工作表。
3. 复制交付目录时带上 `data/tableau`，保持相对路径：`reports/phase6` 下工作簿引用 `../../data/tableau`，`reports/phase6/workbooks` 下引用 `../../../data/tableau`。

## 数据口径

核心经营额 R$ 13,181,027.13，订单数 96,211，买家数（窗口去重）93,104，准时订单 89,672。对账订单 99,441，其中匹配 98,089、金额差异 576、缺商品 775、缺支付 1。复购三种标记：月度复购合计 1,220、回流月数合计 1,826、全窗口去重复购买家 2,789。详见 `docs/phase5.md` 与 `docs/tableau.md`。

## 验证结果

- 2026-12-27 20:10–20:20 期间逐个用本机 Tableau Desktop 2026.3 打开四个业务工作簿与汇总入口（初版）；22:55–23:07 对美化后的 4 个业务主题与汇总入口全部重新打开验证（修复：只有第一个仪表板窗口 `maximized="true"`，避免打开后落到最后一个仪表板导致初始查询为空）。日志 `C:\Users\q1327\Documents\我的 Tableau 存储库\日志\log.txt` 记录 `end-workspace.open-workbook rk=ok`；textscan 行数分别 20/1241/94930/15938/533/80，查询行数与 CSV 一致，未见数据源/公式错误。
- 商品类目工作簿在新增 `类目贡献率（全期）` 计算字段后于 20:54 重新打开验证：open-workbook 2.047s、`query-errors=false`、数据源 1,241 行。
- 截图（7 张，2582x1390，来自 Tableau Desktop 实测 DPI-aware PrintWindow 全窗口抓取）：`reports/phase6/screenshots/overview_dashboard.png`（经营总览）、`category_dashboard.png`（商品类目）、`user_dashboard.png`（用户复购）、`seller_dashboard.png`（商家绩效）、`fulfillment_dashboard.png`（物流履约）、`payment_dashboard.png`（支付结构）、`root_dashboard.png`（汇总入口，默认经营总览）。
- `reports/phase6/validation.json` 由 `phase6_check.py` 生成，记录结构、主题映射、行数、核心校验值、无旧桥接和人工打开证据（`manual_open_evidence`）。
- 日志中的 OpenGL 1282 警告和未使用数据源的 Lazy Connect 告警与本次结果无关，实际查询返回正常。

