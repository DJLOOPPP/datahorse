# 阶段七运行手册

## 前置

- 四台实验机（biz01 / hadoop01 / hadoop02 / hadoop03）已启动，HDFS、YARN、HiveServer2（hadoop03:10000）可用；本机 Tableau Desktop 2026.3。
- 设置集群私钥：`$env:OLIST_IDENTITY = '<集群 SSH 私钥路径>'`（集群 key 路径见项目修复说明；默认 Windows 用户私钥不可直接登录）。

## 全量刷新（从阶段五重新生成 Tableau 交付）

```powershell
# 可选：重跑阶段五（Spark DWS/ADS → 下载 CSV、checks、counts、Hive DDL）
D:\anaconda\python.exe scripts\phase5_build_ads.py
# 手工：在 hadoop03 用 beeline -f sql/phase5/02_marts_hive.sql 登记 17 张 DWS/ADS 表（脚本不自动执行）
D:\anaconda\python.exe scripts\phase5\schema.py
D:\anaconda\python.exe scripts\phase5\load_ads.py
D:\anaconda\python.exe scripts\phase5\validate_mysql.py
D:\anaconda\python.exe scripts\phase5\report.py

# 只刷新 Tableau 层（基于 reports/phase5/ads_*.csv）
D:\anaconda\python.exe scripts\build_tableau_data.py
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py
D:\anaconda\python.exe scripts\phase6_make_twb.py
D:\anaconda\python.exe scripts\phase6_check.py
D:\anaconda\python.exe scripts\phase7_validate.py
```

说明：`scripts/build_tableau_data.py`、`build_tableau_theme_workbooks.py`、`phase6_make_twb.py` 不再产生 `.tab` 桥接文件；数据层是 `data/tableau/olist_ads_*.csv`（UTF-8 无 BOM，含 `order_month_date`）。`scripts/phase5/schema.py` 读取 `sql/phase5/02_marts_hive.sql` 生成 MySQL DDL；`load_ads.py` 会重建 `olist_ads` 8 张表。

## Tableau 使用

- 汇总入口：`reports/phase6/Olist-Commerce-DW.twb`（6 数据源、42 工作表、6 仪表板，默认打开“经营总览”）。
- 四个业务工作簿：`reports/phase6/workbooks/Olist-Commerce-DW_overview.twb、Olist-Commerce-DW_commercial.twb、Olist-Commerce-DW_customer.twb、Olist-Commerce-DW_fulfillment.twb`（每个 1 数据源、7 工作表（4 KPI 卡 + 3 图表）、1 仪表板）。
- 工作簿通过相对路径连接 `data/tableau`：根在 `reports/phase6/` 引用 `../../data/tableau`；主题在 `reports/phase6/workbooks/` 引用 `../../../data/tableau`。复制交付目录时保持该层级。
- 明细类型 / 对账数据：`data/tableau/ads_reconciliation_order.csv`、`ads_reconciliation_summary.csv` 已生成，可在 Tableau 中新建对账主题（当前六主题工作簿未包含）。

## 验证

1. 运行 `scripts/phase6_check.py`、`scripts/phase7_validate.py`（应输出 PASS）。
2. 检查 `reports/phase6/validation.json`（结构/行数/核心校验/无桥接/人工打开证据）、`reports/phase5/mysql_validation.json`、`reports/phase5/marts_counts.json`、`data/tableau/validation.json`、`reports/phase7/validation.json`。
3. 打开汇总入口确认默认进入经营总览且无连接错误；Tableau 日志 `C:\Users\q1327\Documents\我的 Tableau 存储库\日志\log.txt` 中 `end-workspace.open-workbook rk=ok`。
4. 关键指标应一致：商品成交额 R$ 13,181,027.13、订单 96,211、全窗口去重买家 93,104、准时 89,672/有效 96,203、全窗口复购买家 2,789、对账 99,441（98,089 一致 / 576 差额 / 775 缺商品 / 1 缺支付）。
5. 截图留档（7 张，2582x1390）：`reports/phase6/screenshots/overview_dashboard.png`、`category_dashboard.png`、`user_dashboard.png`、`seller_dashboard.png`、`fulfillment_dashboard.png`、`payment_dashboard.png`、`root_dashboard.png`（汇总入口默认经营总览）。


