# 阶段七｜Tableau 工作表制作步骤

## 通用设置

- 工作簿由脚本生成：`scripts/build_tableau_theme_workbooks.py`（6 个主题按业务流程合并为 4 个业务工作簿：overview / commercial / customer / fulfillment）与 `scripts/phase6_make_twb.py`（汇总入口）；数据源连接 `data/tableau/olist_ads_*.csv`（相对路径），无桥接文件。
- 日期轴统一使用 `order_month_date`（日期类型，每月 1 日）。
- 金额字段默认聚合 `SUM`；金额保留两位小数（R$），比率显示 0.0%（数据层格式）。
- 比例字段用 `SUM(分子)/SUM(分母)`，跨月比率用 `{FIXED [order_month_date] : SUM(字段)}` 做同月分母；禁止直接 `AVG(avg_*)` 或 `SUM(ratio)`。
- 计数（买家/商家/订单）用 `COUNTD` 或按订单粒度去重；月度 `buyer_count` 不可跨月相加。
- 每个主题页增加月份筛选器（当前工作簿未内置筛选器，属待增强项）。

## 版式样式（参考 viz_.pdf，已实现）

- 高对比青绿标题条（#0E9FB4，白色粗体标题 + 副标题，含日期范围/Tableau 版本）；
- 浅青口径药丸（#D8F0F5）、4 个 KPI 卡（白底、深色数字 #13212B）、无边框白卡片图表（浅灰蓝页面底 #E6EEF0）、浅青面积图 #7FD5E0 与深青柱形 #0E9FB4 对比、底部口径与数据源脚注；
- 主字体 Microsoft YaHei，图表主色 #0E9FB4（柱形）、强调色 #0A7E90、浅底 #E6EEF0、面积图浅青 #7FD5E0、近黑文字 #13212B；
- Top N：排名图默认 Top10（类目点阵 Top12 类目 × 20 个月），隐藏默认轴标题。

## 已实现工作表（生成结果）

每个主题 7 个工作表（4 个 KPI 卡 + 3 个图表）+ 1 个仪表板；汇总入口 6 个数据源 / 42 个工作表 / 6 个仪表板。

|主题|KPI 卡（4 个）|图表（3 个）|
|---|---|---|
|经营总览|商品成交额、成交订单、月度买家合计、客单价（加权）|月度商品成交额（面积图）、月度订单量、月度客单价|
|商品类目|商品成交额、类目数、头部类目成交额、覆盖月数|类目成交额排名、类目贡献率排名（计算字段“类目贡献率（全期）”）、类目月度明细（点阵图）|
|用户复购|月度复购买家合计、回流买家合计、全窗口复购买家、去重买家数|月度复购买家、首购群成交额、首购群订单量|
|商家绩效|商家数、商家准时率、商家平均评分、商品成交额|商家成交额排名（短ID Top10）、商家准时率排名（加权）、商家月度成交额|
|物流履约|覆盖州数、履约准时率、平均配送天数、物流平均评分|各州准时率排名、各州平均配送天数、履约月度准时率|
|支付结构|支付金额、支付笔数、平均单笔支付、支付方式数|支付方式金额、月度支付金额、支付方式笔数|

## 经营总览

数据源 `olist_ads_overview_month.csv`（20 行）。

1. `月度商品成交额`：列 `order_month_date`，行 `SUM(goods_amount)`，条形图/折线均可；合计 13,181,027.13。
2. `月度订单量`：列 `order_month_date`，行 `SUM(order_count)`；合计 96,211。
3. `月度客单价`：列 `order_month_date`，行 `SUM(goods_amount)/SUM(order_count)`（加权客单价，柱形图）。
4. KPI 卡（已实现）：商品成交额、成交订单（`SUM(order_count)`=96,211）、月度买家合计（`SUM(buyer_count)`=94,930，提示不可当全窗口去重）、客单价（加权，137.00）；主图表为月度商品成交额（面积图）、月度订单量（柱）、月度客单价（柱）。待增强：订单与买家双轴趋势、复购买家趋势；月份筛选器。

## 商品类目

数据源 `olist_ads_category_month.csv`（1,241 行）。

1. `类目成交额排名`：行 `category_label`，列 `SUM(goods_amount)`，降序。
2. `类目贡献率排名`：行 `category_label`，列 `类目贡献率（全期）` = `IF SUM({FIXED [order_month_date] : SUM([goods_amount])}) = 0 THEN NULL ELSE SUM([goods_amount]) / SUM({FIXED [order_month_date] : SUM([goods_amount])}) END`，降序。单月贡献率也可直接用 `contribution_rate`，但跨月合计必须金额加权。
3. `类目月度明细`：列 `order_month_date`，行 `category_label`，金额 `SUM(goods_amount)`。
4. KPI 卡（已实现）：商品成交额、类目数（74）、头部类目成交额（1,229,558）、覆盖月数（20）；类目月度明细为 Top12 类目 × 20 个月点阵图。待增强：地图/热力图、月份筛选。

## 用户复购

数据源 `olist_ads_user_month.csv`（94,930 行）。

1. `月度复购买家`：列 `order_month_date`，行 `SUM(is_repeat_buyer)`（月度复购合计 1,220 人次）。
2. `首购群成交额`：列 `first_order_month`（首购月），行 `SUM(goods_amount)`。
3. `首购群订单量`：列 `first_order_month`，行 `SUM(order_count)`。
4. 复购三种标记：`is_repeat_buyer`（当月 ≥2 单，月度趋势用）、`is_returning_buyer`（回流/老客，月度）、`is_period_repeat_buyer`（全窗口 ≥2 单）。全窗口复购买家 = `COUNTD(IF [is_period_repeat_buyer]=1 THEN [customer_unique_id] END)` = 2,789。
5. KPI 卡（已实现）：月度复购买家合计（1,220）、回流买家合计（1,826）、全窗口复购买家（2,789）、去重买家数（93,104）。待增强：Cohort 月龄热力图（列 `cohort_age_month`，行 `first_order_month`，颜色 `SUM(goods_amount)`）、用户金额分布直方图、月份筛选。

## 商家绩效

数据源 `olist_ads_seller_month.csv`（15,938 行）。

1. `商家成交额排名`：行 `商家短ID`（`LEFT(seller_id, 8)` 计算字段），列 `SUM(goods_amount)`，Top10 降序。
2. `商家准时率排名`：行 `seller_id`，列 `SUM(ontime_order_count)/SUM(eligible_order_count)`（加权，分母仅单商家且时效有效的订单）；建议加 `eligible_order_count` 作提示。
3. `商家月度成交额`：列 `order_month_date`，行 `SUM(goods_amount)`。
4. KPI 卡（已实现）：商家数（2,945）、商家准时率（93.1%）、商家平均评分（4.17，加权）、商品成交额。待增强：准时率评分散点图（列 `SUM(score_sum)/SUM(score_count)`，行 `SUM(ontime_order_count)/SUM(eligible_order_count)`，大小 `SUM(order_count)`），月份筛选。禁止 `AVG(avg_score)`。

## 物流履约

数据源 `olist_ads_fulfillment_month.csv`（533 行）。

1. `各州准时率排名`：行 `customer_state`，列 `SUM(ontime_order_count)/SUM(eligible_order_count)`。
2. `各州平均配送天数`：行 `customer_state`，列 `SUM(delivery_seconds_sum)/SUM(eligible_order_count)/86400`（下单→签收；禁止 `AVG(avg_delivery_days)`）。
3. `履约月度准时率`：列 `order_month_date`，行 `SUM(ontime_order_count)/SUM(eligible_order_count)`。
4. 其他加权口径：平均交接小时 `SUM(handoff_seconds_sum)/SUM(handoff_count)/3600`；平均评分 `SUM(score_sum)/SUM(score_count)`。
5. KPI 卡（已实现）：覆盖州数（27）、履约准时率（93.2%）、平均配送天数（12.5）、物流平均评分（4.16）。待增强：履约量与准时率组合图（列 `SUM(eligible_order_count)`，行准时率，颜色州）、州地图、月份筛选。

## 支付结构

数据源 `olist_ads_payment_month.csv`（80 行）。

1. `支付方式金额`：列 `SUM(payment_amount)`，行 `payment_type`（或颜色 `payment_type`）。
2. `月度支付金额`：列 `order_month_date`，行 `SUM(payment_amount)`，颜色 `payment_type`。
3. `支付方式笔数`：行 `payment_type`，列 `SUM(payment_count)`。
4. 加权支付占比 = `SUM(payment_amount)/SUM({FIXED [order_month_date] : SUM(payment_amount)})`（禁止 `SUM(payment_share)`）。
5. KPI 卡（已实现）：支付金额（15,375,875.44）、支付笔数（100,473）、平均单笔支付（153.03）、支付方式数（4）。待增强：饼图构成、`SUM(payment_count)` 与 `SUM(order_count)` 对比、月份筛选。

## 仪表板验收

- 标题与主题一致；工作簿打开默认进入第一个仪表板（经营总览）。
- 金额显示两位小数，比例显示百分比，排名图默认降序。
- 指标卡与阶段五核心校验值一致：13,181,027.13 / 96,211 / 93,104（全窗口去重）/ 89,672 / 98,089 / 2,789。
- 各工作簿数据源 textscan 行数与 CSV 一致；日志 `end-workspace.open-workbook rk=ok`。
- 现有 6 主题已内置 KPI 卡、Top N 排名与点阵月度明细，且 7 个工作表/主题均已实测打开并截图（7 张）；仍未内置月份筛选器与跨页跳转，属待增强项；验收清单见 `reports/phase7/dashboard_acceptance.csv`。

