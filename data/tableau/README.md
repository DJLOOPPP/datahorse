# Tableau 数据层

这些 CSV 由 `scripts/build_tableau_data.py` 从 `reports/phase5/ads_*.csv` 生成，是 Tableau 工作簿直接连接的数据层。文件使用 UTF-8 编码，日期字段增加了 `order_month_date`（每月 1 日），金额字段保留两位小数，比例字段保留六位小数。

在 Tableau Desktop 中选择“连接到数据”后选择“文本文件”，逐个打开 `olist_ads_*.csv`。每个主题的粒度、主键和行数见 `tableau_sources.csv`，字段口径见 `tableau_data_dictionary.csv`。

推荐按主题使用以下文件：

- 经营总览使用 `olist_ads_overview_month.csv`
- 商品类目使用 `olist_ads_category_month.csv`
- 用户复购使用 `olist_ads_user_month.csv`
- 商家绩效使用 `olist_ads_seller_month.csv`
- 物流履约使用 `olist_ads_fulfillment_month.csv`
- 支付结构使用 `olist_ads_payment_month.csv`

订单对账主题的两张表（`olist_ads_reconciliation_order.csv`、`olist_ads_reconciliation_summary.csv`）保留在数据层，用于对账验收与异常订单下钻。

`reports/phase6/Olist-Commerce-DW.twb` 与 `reports/phase6/workbooks/` 下的四个业务工作簿都通过相对路径直接连接本目录的 CSV，不再使用 `perf_gantt.tab` 之类的桥接文件。

行数（与阶段五 ADS 和 MySQL `olist_ads` 一致）：overview 20、category 1,241、user 94,930、seller 15,938、fulfillment 533、payment 80、reconciliation_order 99,441、reconciliation_summary 188。

