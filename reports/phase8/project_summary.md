# 项目总结

Olist Commerce DW 是一个从原始电商数据到 Tableau 展示的个人数仓项目。项目完成八个阶段：数据探查、经营分析需求、MySQL 业务库（`olist_biz`）、HDFS/Hive/Spark 明细数仓（ODS/DWD）、Spark DWS（9 张）+ ADS（8 张）与 MySQL 展示库（`olist_ads`）、Tableau 数据层与工作簿（汇总入口 + 4 个业务主题）、验收与交付文档、面试材料。

核心指标（全窗口 2017-01～2018-08 delivered，已与 Hive/MySQL/CSV 核对）：商品成交额 R$ 13,181,027.13、订单 96,211、全窗口去重买家 93,104、准时订单 89,672 / 有效 96,203、全窗口复购买家 2,789、支付记录金额 R$ 15,375,875.44、对账 99,441 单（一致 98,089 / 金额差异 576 / 缺商品 775 / 缺支付 1）。

可复现入口：阶段五 `scripts/phase5_build_ads.py`（Spark DWS/ADS）→ `scripts/phase5/schema.py`、`scripts/phase5/load_ads.py`、`scripts/phase5/validate_mysql.py`；Tableau 层 `scripts/build_tableau_data.py`、`scripts/build_tableau_theme_workbooks.py`、`scripts/phase6_make_twb.py`；校验 `scripts/phase6_check.py`、`scripts/phase7_validate.py`。工作簿直接连接 `data/tableau` 真实 ADS CSV，无桥接 `.tab` 文件，已在 Tableau Desktop 2026.3 打开验证。

已知边界：Tableau 当前为按 viz_.pdf 风格美化的脚本生成仪表板（每主题 4 个 KPI 卡 + 3 个图表 + 1 仪表板，汇总入口 6 数据源 / 42 工作表 / 6 仪表板），已实现 KPI 卡、Top N 排名与点阵月度明细；地图/热力图/月份筛选联动等未全部实现；无调度与增量/延迟到达重算验证；无成本/真实退款流水，不计算利润与真实退款率；四个业务工作簿与汇总入口共留 7 张实测截图。详见 `docs/phase7.md` 与 `reports/phase7/dashboard_acceptance.csv`。

