# 阶段七｜指标血缘

`reports/phase7/kpi_catalog.csv` 是 Tableau 指标到 ADS 字段的映射，含实现状态（已实现 / 计算字段 / 设计）。每个指标记录来源文件、粒度、计算方式、单位与验证口径。

## 血缘主链

```text
原始 CSV (data/raw)
  → MySQL olist_biz 原始表 (阶段三)
  → DataX → HDFS → Spark DWD 5 张 (dwd_order / dwd_order_item / dwd_payment / dwd_fulfillment / dwd_reconciliation)
  → Spark DWS 9 张 (dws_*)
  → Spark ADS 8 张 (ads_*) → MySQL olist_ads
  → reports/phase5/ads_*.csv
  → data/tableau/olist_ads_*.csv (+ order_month_date)
  → Tableau 工作簿 (根 + 6 主题)
```

## 核心指标定义

|指标|Tableau / SQL 计算|来源|粒度和口径|
|---|---|---|---|
|商品成交额|`SUM(goods_amount)`|`ads_overview_month`|delivered 窗口内订单商品 `price` 合计，不含运费；全窗口 13,181,027.13|
|订单数|`SUM(order_count)`|`ads_overview_month`|delivered 窗口内去重 `order_id`；全窗口 96,211|
|购买人数（全窗口）|`COUNTD(customer_unique_id)`（窗口筛选）|`ads_user_month`|窗口内去重买家 93,104；`ads_overview_month.buyer_count` 为月度去重，不能跨月相加（月度合计 94,930）|
|客单价|`SUM(goods_amount)/SUM(order_count)`|`ads_overview_month`|全窗口 ≈ R$ 137.00；禁止 `AVG(avg_order_value)`|
|月度复购买家|`SUM(is_repeat_buyer)`|`ads_user_month`|用户当月 ≥2 单；月度合计 1,220（人次）|
|回流买家|`SUM(is_returning_buyer)`|`ads_user_month`|活跃月晚于窗口内首购月；月度合计 1,826（人次）|
|全窗口复购买家|`COUNTD(IF [is_period_repeat_buyer]=1 THEN [customer_unique_id] END)`|`ads_user_month`|窗口内 ≥2 单去重买家；2,789（阶段二 K14）|
|类目贡献率（单月）|`contribution_rate`|`ads_category_month`|类目金额 / 同月全部类目金额（ADS 已算）|
|类目贡献率（跨月）|`SUM(goods_amount)/SUM({FIXED [order_month_date]: SUM(goods_amount)})`|`ads_category_month`|金额加权；禁止 `SUM(contribution_rate)`|
|准时率|`SUM(ontime_order_count)/SUM(eligible_order_count)`|`ads_seller_month` / `ads_fulfillment_month`|仅完整履约时间且签收不早于下单的有效单为分母；全窗口 89,672/96,203|
|商家/履约平均评分|`SUM(score_sum)/SUM(score_count)`|`ads_seller_month` / `ads_fulfillment_month`|`score_count=0` 返回 NULL 不补 0；全窗口 score_sum 397,176 / score_count 95,560|
|平均配送天数|`SUM(delivery_seconds_sum)/SUM(eligible_order_count)/86400`|`ads_fulfillment_month`|下单→签收天数，非签收减发货|
|平均交接小时|`SUM(handoff_seconds_sum)/SUM(handoff_count)/3600`|`ads_fulfillment_month`|下单→交承运商|
|支付金额|`SUM(payment_amount)`|`ads_payment_month`|窗口内 delivered 订单支付记录合计 15,375,875.44；支付记录粒度|
|支付占比（跨月）|`SUM(payment_amount)/SUM({FIXED [order_month_date]: SUM(payment_amount)})`|`ads_payment_month`|按支付记录金额加权；禁止 `SUM(payment_share)`|
|对账差额|`SUM(gap_amount)`|`ads_reconciliation_order`|订单应付与支付差额，正负保留，不是退款|
|对账状态分布|按 `match_status` 计 `order_count`|`ads_reconciliation_summary`|MATCH 98,089 / DIFFERENCE 576 / ITEM_MISSING 775 / PAYMENT_MISSING 1|

## 使用规则

- 趋势图优先使用 `order_month_date`（日期类型，每月 1 日），避免月份文本按字典序。
- 比例指标用分子和/分母和，或 Tableau `FIXED` 月度分母做金额加权，避免简单平均/简单求和造成小样本偏差。
- 用户主题使用 `customer_unique_id`，商家主题使用 `seller_id`；计数用 `COUNTD`。
- 支付主题保留支付记录粒度（`payment_count` 与 `order_count` 允许不同）；对账主题保留订单粒度，用于异常下钻。
- 经营窗口 `order_month BETWEEN '2017-01' AND '2018-08'` 且 delivered；财务对账全历史全状态。
- 校验来源：`reports/phase5/checks.json`、`reports/phase5/mysql_validation.json`、`reports/phase5/marts_counts.json`、`reports/phase7/validation.json`。
