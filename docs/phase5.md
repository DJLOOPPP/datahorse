# 第五阶段｜DWS、ADS 与 MySQL 展示库

## 目标与数据流

在阶段四 DWD 明细之上建立可复用的 DWS 主题汇总和面向展示的 ADS 表，并在 `biz01` 的 MySQL 中落地 `olist_ads`，为 Tableau 提供稳定数据源。

```text
HDFS DWD Parquet (load_20261227_020058)
  dwd_order / dwd_order_item / dwd_payment / dwd_fulfillment / dwd_reconciliation
        ↓  Spark 3.0.0 (PySpark, local[2], hive 3.1.2 metastore thrift://hadoop03:9083)
DWS 9 张（列式 Parquet，HDFS marts_20261227/dws）
        ↓  轻度派生（加比率、月度复购人数等）
ADS 8 张（HDFS marts_20261227/ads，并登记 Hive olist_dw.ads_*）
        ↓  导出 CSV → scripts/phase5/load_ads.py
MySQL olist_ads（8 张 InnoDB 表，utf8mb4_bin）
```

- 经营窗口：`order_month BETWEEN '2017-01' AND '2018-08'` 且 `delivered`，共 20 个月。
- 财务对账：全历史、全状态，订单粒度。
- 金额统一用 DECIMAL：金额 2 位、比率 6 位；比率分母为 0 时返回 NULL。

## DWS 表（9 张）

|表|粒度|行数|说明|
|---|---|---:|---|
|`dws_order_wide`|订单（全历史）|99,441|订单主表左连对账与履约派生字段：`is_ontime`、`is_late`、`delivery_days`、`handoff_hours`、`representative_score` 等|
|`dws_trade_month`|下单月×窗口|20|窗口内 delivered 订单的月度可加度量：`order_count`、`buyer_count`、`goods_amount`、`freight_amount`、`item_count`、`paid_amount`|
|`dws_category_month`|下单月×类目|1,241|窗口内 delivered 商品行聚合，仅保留实际出现的组合（无类目填充）|
|`dws_user_month`|用户×活跃月|94,930|`order_count`、`goods_amount`、`first_order_month`、`cohort_age_month` 与三种复购标记|
|`dws_seller_month`|下单月×商家|15,938|销售聚合；服务指标仅统计“整单只有一个商家”且时效有效的订单（单商家资格在筛选前判定）|
|`dws_fulfillment_month`|下单月×客户州|533|`eligible_order_count`、`ontime_order_count`、`late_order_count`、`delivery_seconds_sum`、`handoff_seconds_sum`、`handoff_count`、`score_sum`、`score_count`|
|`dws_payment_month`|下单月×支付方式|80|支付记录粒度聚合，金额、笔数、去重订单数|
|`dws_recon_order`|订单（全历史）|99,441|对账明细（同 `ads_reconciliation_order` 来源）|
|`dws_recon_month`|下单月×状态×对账状态|188|仅聚合实际存在的组合（无全笛卡尔填充）|

## ADS 表（8 张，MySQL `olist_ads`）

|表|粒度|行数|导出 CSV|主要列|
|---|---|---:|---|---|
|`ads_overview_month`|下单月|20|`reports/phase5/ads_overview_month.csv`|`order_month`, `order_count`, `buyer_count`, `goods_amount`, `freight_amount`, `item_count`, `paid_amount`, `avg_order_value`, `repeat_buyer_count`|
|`ads_category_month`|下单月×类目|1,241|`reports/phase5/ads_category_month.csv`|`goods_amount`, `freight_amount`, `item_count`, `order_count`, `contribution_rate`|
|`ads_user_month`|用户×活跃月|94,930|`reports/phase5/ads_user_month.csv`|`customer_unique_id`, `order_month`, `order_count`, `first_order_month`, `goods_amount`, `is_repeat_buyer`, `is_returning_buyer`, `is_period_repeat_buyer`, `cohort_age_month`|
|`ads_seller_month`|下单月×商家|15,938|`reports/phase5/ads_seller_month.csv`|销售列 + `single_seller_order_count`, `eligible_order_count`, `ontime_order_count`, `score_sum`, `score_count`, `avg_score`, `ontime_rate`|
|`ads_fulfillment_month`|下单月×客户州|533|`reports/phase5/ads_fulfillment_month.csv`|`order_count`, `eligible_order_count`, `ontime_order_count`, `late_order_count`, 秒数/计数和, `avg_delivery_days`, `avg_handoff_hours`, `avg_score`, `ontime_rate`|
|`ads_payment_month`|下单月×支付方式|80|`reports/phase5/ads_payment_month.csv`|`payment_amount`, `payment_count`, `order_count`, `payment_share`|
|`ads_reconciliation_order`|订单（全历史）|99,441|`reports/phase5/ads_reconciliation_order.csv`|订单状态、下单月、商品/运费/应核、支付、差额、`match_status`|
|`ads_reconciliation_summary`|下单月×状态×对账状态|188|`reports/phase5/ads_reconciliation_summary.csv`|`order_count`, `due_amount`, `paid_amount`, `gap_amount`|

合计 8 张 ADS 共 212,371 行。

### 关键字段口径

- `contribution_rate = goods_amount / 当月全部类目 goods_amount`（ADS 计算并保留 6 位）。
- `payment_share = payment_amount / 当月全部支付方式 payment_amount`（按支付记录金额）。
- `avg_order_value = goods_amount / order_count`（不要对各月客单价做简单平均）。
- `is_repeat_buyer`：用户当月成交订单数 ≥ 2（月度复购，用于月度趋势）。
- `is_returning_buyer`：用户当月有成交且月份晚于其窗口内首购月（回流/老客；用户首次出现后的活跃月）。
- `is_period_repeat_buyer`：用户在全窗口 2017-01～2018-08 内成交订单数 ≥ 2（用于全窗口复购买家数）。
- 三种复购标记互不等价：月度复购之和 1,220；回流月数之和 1,826；全窗口去重复购买家 2,789。
- `avg_score = score_sum / score_count`，仅在有时效资格且存在代表评分的订单上统计；`score_count=0` 时为 NULL，不补 0。
- `avg_delivery_days = delivery_seconds_sum / eligible_order_count / 86400`；`avg_handoff_hours = handoff_seconds_sum / handoff_count / 3600`。
- 月度 `buyer_count` 不可跨月相加；全窗口去重买家为 93,104。

## 校验结果（reports/phase5/）

- `checks.json`：Spark 侧校验，全部通过。核心值：`overview_orders=96211`、`overview_goods_cents=1318102713`、`overview_buyers=93104`、`fulfillment_eligible=96203`、`fulfillment_ontime=89672`、`payment_cents=1537587544`、`recon_orders=99441`、`recon_match=98089`、`recon_mismatch=576`、`period_repeat_buyers_full_window=2789`、`fulfillment_score_count=95560`、`fulfillment_handoff_count=96025`。
- `recon_match=98089`、`recon_mismatch=576` 这里只统计 `match_status` 为 `MATCH`/`DIFFERENCE`；另有 `ITEM_MISSING=775`、`PAYMENT_MISSING=1`，总订单 99,441。
- `marts_counts.json`：9 张 DWS 与 8 张 ADS 行数；Hive 侧 `hive_counts.log` 与之一致。
- `mysql_validation.json`：MySQL 8 张表行数、对账状态分布、总览汇总（`goods_amount=13181027.13`、`paid_amount=15375875.44`）、用户标记、履约统计；由 `scripts/phase5/validate_mysql.py` 生成。
- `spark_marts.log`：Spark 运行日志（含 `ALL_CHECKS_PASS`）。

## 运行步骤

```powershell
$env:OLIST_IDENTITY = '<集群 SSH 私钥路径>'

# Spark 生成 DWS/ADS，下载 CSV、checks、counts、Hive DDL；约 1-3 分钟
D:\anaconda\python.exe scripts/phase5_build_ads.py

# 在 hadoop03 以 hadoop 用户通过 beeline -f sql/phase5/02_marts_hive.sql 登记 17 张表到 olist_dw
# 登录路径/Beeline 因实验机环境而异，日志见 reports/phase5/hive_register.log、hive_counts.log

# 生成 MySQL DDL（sql/phase5/01_schema.sql）并装载 8 张表（重建 olist_ads）
D:\anaconda\python.exe scripts\phase5\schema.py
D:\anaconda\python.exe scripts\phase5\load_ads.py

# 校验与报表页
D:\anaconda\python.exe scripts\phase5\validate_mysql.py
D:\anaconda\python.exe scripts\phase5\report.py
```

说明：

- `scripts/phase5_build_ads.py` 以 `root@192.168.46.147` 上传脚本，再 `su - hadoop` 执行 `spark-submit --master local[2]`；Spark 3.0.0 缺 Hive JDBC/Jackson 依赖，需显式指定 `jackson-core-asl-1.9.13.jar`、`jackson-mapper-asl-1.9.13.jar` 与 `SPARK_DIST_CLASSPATH=$(hadoop classpath)`。
- `scripts/phase5/schema.py` 以 `sql/phase5/02_marts_hive.sql` 为唯一类型来源生成 MySQL DDL，并带主键。
- `scripts/phase5/load_ads.py` 读取 CSV（utf-8-sig）、空串转 NULL、数字直接写、字符串转十六进制 `CONVERT(0x.. USING utf8mb4)` 后批量 INSERT（每批 500 行），日志位于 `reports/phase5/*.log`。
- `scripts/phase5/report.py` 生成 `reports/phase5/index.html`（卡片、指标表、对账分布与阶段六入口链接）。

## 已知边界

- 阶段五采用 Spark local[2] 单节点执行（结果导向的正确性验证，不代表分布式吞吐）；hadoop01 的 HDFS 作为输入输出存储，Hive metastore 仅用于登记。
- MySQL 使用 root 的 `--login-path=olist` 装载，未创建长期 Tableau 只读账号。
- 类目/支付主题为月度等权或金额口径的 ADS 列；跨月汇总的加权计算约定见 `docs/phase7_tableau_build_steps.md` 与 Tableau 计算字段。
- `sql/phase5/01_database.sql` 仅用于单独创建库，`01_schema.sql` 含 `DROP TABLE IF EXISTS`，重复执行会重建 ADS 表。
