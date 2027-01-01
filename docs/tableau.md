# 第五阶段｜DWS、ADS 和 Tableau 数据接口

## 数据流

```text
DWD Parquet / Hive
       ↓  Spark 聚合（scripts/phase5/spark_dws_ads.py）
DWS 9 张（HDFS marts_20261227/dws，登记 olist_dw）
       ↓  派生比率与展示粒度
ADS 8 张（HDFS marts_20261227/ads，MySQL olist_ads）
       ↓  build_tableau_data.py
data/tableau/*.csv（表头 + order_month_date，UTF-8 无 BOM）
       ↓
Tableau Desktop 2026.3 工作簿（根 1 个 + 业务工作簿 4 个，覆盖 6 个主题）+ 浏览器看板 reports/tableau/index.html
```

八张表均为 Tableau 可直接连接的主题表。Tableau 不应把商品、支付、评价三张明细直接物理连接；订单级数据使用 `ads_reconciliation_order`，金额字段先在表内聚合后再计算比率。

## MySQL 连接

- 主机 `192.168.46.148`，端口 `3306`，数据库 `olist_ads`，字符集 `utf8mb4`。
- 当前实验阶段使用 `mysql --login-path=olist`（root）完成导入和验收，未创建长期 Tableau 只读账号；正式交付前应创建只读用户。
- 经营页过滤 `order_month BETWEEN '2017-01' AND '2018-08'`；财务对账页默认全历史、全状态。
- Tableau 工作簿实际连接 `data/tableau` 下的 CSV（通过相对路径），不是直连 MySQL；如需直连 MySQL，应使用 6 张主题表（对账明细页可额外接入 2 张对账表）。

## 主题表（以 MySQL `olist_ads` / `reports/phase5/ads_*.csv` 为准）

|表|一行代表|Tableau 用途|行数|
|---|---|---|---:|
|ads_overview_month|一个下单月|经营总览 KPI 和趋势|20|
|ads_category_month|下单月 × 类目（仅实际组合）|类目贡献、销售件数|1,241|
|ads_user_month|用户 × 活跃月|首购月、复购、Cohort|94,930|
|ads_seller_month|下单月 × 商家|商家销售和单商家服务指标|15,938|
|ads_fulfillment_month|下单月 × 客户州|准时率、延迟、评分|533|
|ads_payment_month|下单月 × 支付方式|支付构成|80|
|ads_reconciliation_order|订单（全历史全状态）|财务明细、差额筛选|99,441|
|ads_reconciliation_summary|下单月 × 状态 × 对账状态（仅实测组合）|对账结果分布|188|

Tableau 数据层 `data/tableau` 增加了 `order_month_date`（每月 1 日）用于连续时间轴，以及与 ADS 一致的金额/比率格式；字段见 `data/tableau/tableau_data_dictionary.csv`。

## 复购口径说明（重要）

`ads_user_month` 同时提供三个标记，避免混用：

- `is_repeat_buyer`：该用户**当月**成交订单数 ≥ 2。月度趋势可用 `SUM(is_repeat_buyer)`，合计 1,220（人次，不可当作全窗口去重）。原文档把它描述为“活跃月晚于首购月”是错误说明，已更正。
- `is_returning_buyer`：当月有成交且月份晚于窗口内首购月（回流/二次活跃，月度口径），合计 1,826 人次。
- `is_period_repeat_buyer`：全窗口 2017-01～2018-08 成交订单数 ≥ 2 的买家标记，跨月保持为 1；用 `COUNTD` 统计全窗口复购买家 = 2,789（与阶段二 K14 定义一致）。

## Tableau 计算约定

- 商品额 `SUM(goods_amount)`；客单价 `SUM(goods_amount) / SUM(order_count)`，不能平均各月客单价。
- 类目贡献率单月 = 类目金额 / 同月全部类目金额；跨月合计应使用 `SUM(goods_amount) / SUM({FIXED [order_month_date] : SUM(goods_amount)})`（金额加权），不能直接 `SUM(contribution_rate)`。
- 支付占比 `SUM(payment_amount) / SUM({FIXED [order_month_date] : SUM(payment_amount)})`（单月；跨月同理）。
- 用户和商家数量使用 `COUNTD` 业务键；月度 `buyer_count` 不可跨月累加。
- 准时率 `SUM(ontime_order_count) / SUM(eligible_order_count)`；缺时效订单不补到分母。
- 平均评分 `SUM(score_sum) / SUM(score_count)`（分母 0 返回 NULL）；平均配送天数 `SUM(delivery_seconds_sum) / SUM(eligible_order_count) / 86400`；平均交接小时 `SUM(handoff_seconds_sum) / SUM(handoff_count) / 3600`。
- 对账一致率按 `match_status` 分组统计订单数；`gap_amount` 正负保留，不能把差额当退款。
- `ads_fulfillment_month.avg_delivery_days` 口径是下单→签收天数（`dwd_fulfillment.delivery_seconds`），不是签收减发货；`handoff_hours` 是下单→交承运商。

## Tableau 工作簿交付

- 根工作簿 `reports/phase6/Olist-Commerce-DW.twb`：6 个数据源、42 个工作表、6 个仪表板；打开后默认进入“经营总览”。
- 四个业务工作簿 `reports/phase6/workbooks/Olist-Commerce-DW_{overview,commercial,customer,fulfillment}.twb`：经营总览与物流履约为 1 数据源 / 7 工作表 / 1 仪表板，商品与商家、用户与支付为 2 数据源 / 14 工作表 / 2 仪表板（每个主题 7 工作表：4 个 KPI 卡 + 3 个图表），直接连接 `data/tableau/olist_ads_*.csv`；无 `perf_gantt.tab` 或 `.tab` 桥接文件。
- 已在本机 Tableau Desktop 2026.3 逐个打开验证（`end-workspace.open-workbook rk=ok`，textscan 实际读取行数正确），四个业务工作簿与汇总入口共 7 张截图（2582x1390，DPI-aware 全窗口抓取）见 `reports/phase6/screenshots/`。
- 当前已参考 `viz_.pdf` 风格完成高对比青绿主题美化（2026-12-28 加强对比）：高对比青绿标题条与柱形、浅灰蓝页面底上的白色无边框卡片、浅青口径药丸、深色 KPI 数字、浅青面积图，以及 Top N 排名/点阵月度明细；地图、热力图、Tableau 内月份筛选联动等增强项见 `docs/phase7_tableau_build_steps.md`，尚未实现。页面命名原“支付对账”在主题工作簿中为“支付结构”，对账明细保留在 `data/tableau` 供扩展。

## 浏览器看板（GitHub Pages）

- `reports/tableau/index.html` 使用与 Tableau 工作簿相同的青绿调色板（主色 `#0E9FB4`、深青 `#0A7E90`、浅青 `#D8F0F5` / 面积 `#7FD5E0`、页面底 `#E6EEF0`、卡片 `#FFFFFF`、文字 `#13212B`），布局对应 Tableau 的青绿标题条、口径胶囊、KPI 卡、趋势面积图和排名条形图。
- 交互：四个主题页签、月份下拉与重置按钮、趋势节点点击（支持键盘 Enter/Space）联动月份筛选、顶部筛选状态胶囊同步；快速切换/筛选时有渲染竞态守卫。排行口径与 Tableau Top N 一致：商家准时率 Top 10 限定成交额 Top 10 商家，州准时率 Top 12 限定订单量 Top 12 州，避免小样本卖家 100% 挤占榜单。
- 自动化：`scripts/browser_e2e.py` 使用本机 Microsoft Edge headless + CDP（依赖 websocket-client、requests；缺 Edge/依赖时打印 SKIP 退出 0），覆盖首屏、四页签 KPI/图表、2018-08 与 2018-05 月份筛选及页签组合、趋势点击联动、重置、排行口径、无未捕获 JS 异常；`--shots DIR` 可输出截图，仓库截图见 `reports/tableau/screenshots/`（`browser_{overview,commercial,customer,fulfillment}.png`，1280×1500）。

