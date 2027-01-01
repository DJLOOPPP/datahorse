# 阶段七｜六个 Tableau 主题页设计

> 状态说明（2026-12-27）：本文件保留阶段二/七的设计基线；当前实际交付为脚本生成的 4 个业务工作簿 + 1 个汇总入口，每个主题 7 个工作表（4 个 KPI 卡 + 3 个图表）+ 1 个仪表板。下列“图表建议”中标注已实现/待增强的对应关系见各节与 `docs/phase7.md`。所有主题数据均来自 `data/tableau/olist_ads_*.csv`（由真实 ADS 生成，无桥接 `.tab`）；日期轴统一 `order_month_date`。
>
> 版式：2026-12-27 已参考 `viz_.pdf` 完成青绿主题美化，2026-12-28 加强对比（高对比青绿标题条与柱形、浅灰蓝页面底上的白色无边框卡片、浅青口径药丸、深色 KPI 数字、浅青面积图，Top N 排名、点阵月度明细）。

## 经营总览

- 主数据集 `olist_ads_overview_month.csv`（20 行）
- 时间维度 `order_month_date`
- 核心指标 `goods_amount`、`order_count`、`buyer_count`（月度去重，不可跨月相加，全窗口 `COUNTD(customer_unique_id)`=93,104）、`avg_order_value`（`SUM(goods_amount)/SUM(order_count)`）、`repeat_buyer_count`（月度复购买家数）
- 图表建议：KPI 卡顶栏（商品成交额、成交订单、月度买家合计、客单价（加权））、月度商品成交额趋势、月度订单趋势、月度客单价（已实现）；订单与买家双轴趋势、复购买家趋势（待增强）
- 业务口径：经营额使用商品金额（不含运费），订单口径按 delivered 订单聚合，平均客单价不使用支付金额代替；月度复购合计 1,220 不是全窗口复购人数。

## 商品类目

- 主数据集 `olist_ads_category_month.csv`（1,241 行）
- 维度 `category_label`、`order_month_date`
- 指标 `goods_amount`、`item_count`、`order_count`、`contribution_rate`
- 图表建议：类目成交额排名、类目贡献率排名（已实现，使用计算字段“类目贡献率（全期）”= 类目金额 / 同月全部类目金额，按 `FIXED` 月度分母加权）、类目月度明细（已实现）
- 待增强：地图/热力图、月份筛选
- 业务口径：类目贡献率的分母是同月所有类目商品金额；跨月合计不能 `SUM(contribution_rate)`。

## 用户复购

- 主数据集 `olist_ads_user_month.csv`（94,930 行）
- 维度 `customer_unique_id`、`first_order_month`、`order_month_date`、`cohort_age_month`
- 指标 `goods_amount`、`order_count`、`is_repeat_buyer`（月度复购：当月 ≥2 单）、`is_returning_buyer`（回流/老客：活跃月晚于首购月）、`is_period_repeat_buyer`（全窗口 ≥2 单）
- 图表建议：KPI 卡顶栏（月度复购买家合计、回流买家合计、全窗口复购买家、去重买家数）、月度复购买家趋势、首购群成交额、首购群订单量（已实现）；Cohort 月龄热力图、用户金额分布直方图、月度回流趋势（待增强）
- 业务口径：用 `customer_unique_id` 识别买家，不要把订单客户 ID 当用户 ID；全窗口复购买家用 `COUNTD(IF [is_period_repeat_buyer]=1 THEN [customer_unique_id] END)` = 2,789。

## 商家绩效

- 主数据集 `olist_ads_seller_month.csv`（15,938 行）
- 维度 `seller_id`、`order_month_date`
- 指标 `goods_amount`、`order_count`、`eligible_order_count`、`ontime_order_count`、`ontime_rate`、`avg_score`、`score_sum`、`score_count`
- 图表建议：KPI 卡顶栏（商家数、商家准时率、商家平均评分、商品成交额）、商家成交额排名（Top10，商家短ID）、商家准时率排名、商家月度成交额（已实现）；准时率评分散点图（`SUM(score_sum)/SUM(score_count)` 与 `SUM(ontime_order_count)/SUM(eligible_order_count)`，大小 `SUM(order_count)`，待增强）
- 业务口径：准时率分母只包含具备完整履约时间的订单；平均评分必须加权 `SUM(score_sum)/SUM(score_count)`，不能 `AVG(avg_score)`。

## 物流履约

- 主数据集 `olist_ads_fulfillment_month.csv`（533 行）
- 维度 `customer_state`、`order_month_date`
- 指标 `eligible_order_count`、`ontime_order_count`、`late_order_count`、`ontime_rate`、`avg_delivery_days`、`avg_handoff_hours`、`avg_score`、`delivery_seconds_sum`、`handoff_seconds_sum`、`handoff_count`、`score_sum`、`score_count`
- 图表建议：KPI 卡顶栏（覆盖州数、履约准时率、平均配送天数、物流平均评分）、州级准时率排名、州平均配送天数、月度履约准时率（已实现，均为加权）；履约量与准时率组合图、州地图（待增强）
- 业务口径：订单量和准时率需同时展示，避免小样本州误判；平均配送天数 = `SUM(delivery_seconds_sum)/SUM(eligible_order_count)/86400`（下单→签收，不是签收减发货）；交接小时 = `SUM(handoff_seconds_sum)/SUM(handoff_count)/3600`。

## 支付结构

- 主数据集 `olist_ads_payment_month.csv`（80 行）
- 维度 `payment_type`、`order_month_date`
- 指标 `payment_amount`、`payment_count`、`order_count`、`payment_share`
- 图表建议：KPI 卡顶栏（支付金额、支付笔数、平均单笔支付、支付方式数）、支付方式金额、月度支付金额、支付方式笔数（已实现）；饼图构成、支付笔数与订单数对比、加权支付占比（待增强，占比公式 `SUM(payment_amount)/SUM({FIXED [order_month_date]: SUM(payment_amount)})`）
- 业务口径：支付笔数可能大于订单数，因为一个订单可以有多条支付记录；支付占比跨月不可 `SUM(payment_share)`。

## 数据层扩展（对账）

- `ads_reconciliation_order`（99,441 行）与 `ads_reconciliation_summary`（188 行）已进入 `data/tableau/ads_reconciliation_order.csv`、`ads_reconciliation_summary.csv`，供后续制作对账主题工作簿；当前六主题工作簿未包含对账页。对账状态分布：MATCH 98,089 / DIFFERENCE 576 / ITEM_MISSING 775 / PAYMENT_MISSING 1。


