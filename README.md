# Olist Commerce DW

## 项目定位

Olist 巴西电商经营分析数仓。项目从订单、商品、买家、商家、支付、评价和物流数据出发，完成数据接入、ODS/DWD/DWS/ADS 分层建模、质量校验和 Tableau 经营分析看板交付。

## 项目入口

- [项目主页](reports/index.html)
- [浏览器看板（交互式，GitHub Pages）](reports/tableau/index.html)
- [Tableau 看板入口](reports/phase6/index.html)
- [数据集市验证](reports/phase5/index.html)
- [离线看板预览](reports/phase7/dashboard_mockups.html)

## Tableau 交付

Tableau 看板按业务流程合并为四个工作簿，减少重复打开和重复维护。

| 工作簿 | 业务内容 |
|---|---|
| `Olist-Commerce-DW_overview.twb` | 经营总览 |
| `Olist-Commerce-DW_commercial.twb` | 商品类目 + 商家绩效 |
| `Olist-Commerce-DW_customer.twb` | 用户复购 + 支付结构 |
| `Olist-Commerce-DW_fulfillment.twb` | 物流履约 |

工作簿直接连接 `data/tableau` 下的 CSV，可在 Tableau Desktop 中打开；汇总入口 `reports/phase6/Olist-Commerce-DW.twb` 保留 6 个数据源 / 42 个工作表 / 6 个仪表板。四个业务工作簿与数据文件需要保持项目目录层级不变。

另提供浏览器看板 [reports/tableau/index.html](reports/tableau/index.html)，由 `scripts/build_browser_data.py` 从同一套 `data/tableau` CSV 生成 `reports/tableau/data/*.csv` 与 `summary.json`。浏览器看板与 Tableau 工作簿统一为同一套高对比青绿风格，支持月份筛选、四个主题页签、趋势图节点点击（含键盘操作）联动筛选与重置；交互由 `scripts/browser_e2e.py`（Edge headless + CDP）自动验证，并随 GitHub Pages 自动发布。

## 技术栈

Python、DataX、MySQL、HDFS、Hive、Spark、YARN、Tableau。

## 复现

```powershell
D:\anaconda\python.exe scripts\build_tableau_data.py
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py
D:\anaconda\python.exe scripts\phase6_make_twb.py
D:\anaconda\python.exe scripts\build_browser_data.py
D:\anaconda\python.exe scripts\phase6_check.py
D:\anaconda\python.exe scripts\browser_e2e.py
D:\anaconda\python.exe scripts\run_checks.py
```

核心结果包括商品成交额 R$ 13,181,027.13、经营订单 96,211、买家 93,104 和准时订单 89,672。
