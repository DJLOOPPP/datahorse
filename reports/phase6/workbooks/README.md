# 六个主题 Tableau 工作簿

这些工作簿由 `scripts/build_tableau_theme_workbooks.py` 生成，数据源直接连接 `data/tableau` 下的 ADS CSV（相对路径 `../../../data/tableau`），无 `.tab` 桥接文件。每个工作簿含 1 个数据源、7 个工作表（4 个 KPI 卡 + 3 个图表）、1 个仪表板；版式参考 viz_.pdf 美化并于 2026-12-28 加强对比（高对比青绿标题条与柱形 #0E9FB4、浅灰蓝页面底 #E6EEF0 上的白色无边框卡片、浅青口径药丸 #D8F0F5、深色 KPI 数字 #13212B、浅青面积图 #7FD5E0）。

|主题|工作簿|数据源 CSV|行数|
|---|---|---|---:|
|经营总览|`Olist-Commerce-DW_overview.twb`|`olist_ads_overview_month.csv`|20|
|商品类目|`Olist-Commerce-DW_category.twb`|`olist_ads_category_month.csv`|1,241|
|用户复购|`Olist-Commerce-DW_user.twb`|`olist_ads_user_month.csv`|94,930|
|商家绩效|`Olist-Commerce-DW_seller.twb`|`olist_ads_seller_month.csv`|15,938|
|物流履约|`Olist-Commerce-DW_fulfillment.twb`|`olist_ads_fulfillment_month.csv`|533|
|支付结构|`Olist-Commerce-DW_payment.twb`|`olist_ads_payment_month.csv`|80|

`Olist-Commerce-DW.twb`（汇总入口）位于上一级目录，包含 6 个数据源、42 个工作表和 6 个仪表板，默认进入“经营总览”。工作簿结构与行数由 `scripts/phase6_check.py` 校验，清单见 `manifest.csv`。复制交付目录时保持 `reports/phase6/` 与 `data/tableau/` 的相对层级。
