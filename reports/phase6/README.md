# 阶段六 Tableau 交付

- 汇总工作簿：`Olist-Commerce-DW.twb`，包含 6 个 ADS 数据源、42 个工作表和 6 个仪表板。
- 日常业务工作簿：`workbooks/Olist-Commerce-DW_overview.twb`、`Olist-Commerce-DW_commercial.twb`、`Olist-Commerce-DW_customer.twb`、`Olist-Commerce-DW_fulfillment.twb`。商品与商家、用户与支付分别合并，减少重复打开和维护。
- 可复现数据层由 `scripts/build_tableau_data.py` 从阶段五 ADS 生成 8 张 CSV。工作簿由 `scripts/build_tableau_theme_workbooks.py` 和 `scripts/phase6_make_twb.py` 生成，直接连接 `data/tableau`，不含 `.tab` 桥接文件。
- 结构与数据校验见 `validation.json`，校验脚本为 `scripts/phase6_check.py`。历史候选文件仅保存在 `archive/`，不参与运行。

复制交付目录时保持 `reports/phase6/`、`reports/phase6/workbooks/` 和 `data/tableau/` 的相对层级。Tableau Desktop 打开时请从 [Tableau 看板入口](index.html) 选择业务工作簿。
