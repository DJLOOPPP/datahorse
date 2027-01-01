# Olist Commerce DW

## 项目定位

Olist 巴西电商经营分析数仓。项目从订单、商品、买家、商家、支付、评价和物流数据出发，完成数据接入、ODS/DWD/DWS/ADS 分层建模、质量校验和 Tableau 经营分析看板交付。

## 项目入口

- [项目主页](reports/index.html)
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

工作簿直接连接 `data/tableau` 下的 CSV，可在 Tableau Desktop 中打开。四个工作簿与数据文件需要保持项目目录层级不变。

## 技术栈

Python、DataX、MySQL、HDFS、Hive、Spark、YARN、Tableau。

## 复现

```powershell
D:\anaconda\python.exe scripts\build_tableau_data.py
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py
D:\anaconda\python.exe scripts\phase6_make_twb.py
D:\anaconda\python.exe scripts\phase6_check.py
```

核心结果包括商品成交额 R$ 13,181,027.13、经营订单 96,211、买家 93,104 和准时订单 89,672。
