# 阶段六 Tableau 交付

- 汇总入口：`Olist-Commerce-DW.twb`（6 数据源、42 工作表、6 仪表板），直接连接 `data/tableau` 下 6 张经营主题 CSV（相对目录 `../../data/tableau`），不含任何 `.tab` 桥接文件。
- 六个主题工作簿：`workbooks/Olist-Commerce-DW_*.twb`（每个 1 数据源、7 工作表（4 KPI 卡 + 3 图表）、1 仪表板），相对目录 `../../../data/tableau`。
- 可复现数据层由 `scripts/build_tableau_data.py` 从 `reports/phase5/ads_*.csv` 生成（8 张 CSV、UTF-8 无 BOM、增加 `order_month_date`），主题工作簿由 `scripts/build_tableau_theme_workbooks.py`、汇总入口由 `scripts/phase6_make_twb.py` 生成。
- Tableau Desktop 2026.3 已逐个打开验证（日志 `end-workspace.open-workbook rk=ok`；textscan 行数 20/1241/94930/15938/533/80），六个主题与汇总入口共 7 张截图位于 `screenshots/`（overview/category/user/seller/fulfillment/payment_dashboard.png 与 root_dashboard.png，2582x1390）。
- 结构/数据校验见 `validation.json`（`scripts/phase6_check.py` 生成）；历史手写 XML 与旧 `.tab` 候选仅保存在 `archive/`，不参与运行。详见 `../../docs/phase6.md`、`../../docs/phase6_tableau_repro.md`。
