# 四个业务 Tableau 工作簿

工作簿由 `scripts/build_tableau_theme_workbooks.py` 生成，直接连接 `data/tableau` 下的 ADS CSV，不使用桥接文件。关联度高的主题已合并到同一个工作簿，打开入口从六个减少为四个。

|工作簿|包含的业务主题|数据源|仪表板|
|---|---|---|---:|
|`Olist-Commerce-DW_overview.twb`|经营总览|经营月度表|1|
|`Olist-Commerce-DW_commercial.twb`|商品类目、商家绩效|类目月度表、商家月度表|2|
|`Olist-Commerce-DW_customer.twb`|用户复购、支付结构|用户月度表、支付月度表|2|
|`Olist-Commerce-DW_fulfillment.twb`|物流履约|履约月度表|1|

合并工作簿中的每个业务主题仍保留独立数据源、4 个 KPI 工作表和 3 个分析图表。复制交付目录时保持 `reports/phase6/`、`reports/phase6/workbooks/` 与 `data/tableau/` 的相对层级。

汇总工作簿 `reports/phase6/Olist-Commerce-DW.twb` 保留全部六个 ADS 数据源，便于需要一次性查看全部主题时使用。日常分析推荐从四个业务工作簿进入。
