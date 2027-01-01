# Olist Commerce DW

## 项目定位

Olist 电商数仓与经营分析平台，覆盖数据接入、分层建模、批处理 ETL、ADS 主题集市、数据质量验证和 Tableau 展示。

## 面试入口

- 项目作品集 [reports/portfolio/index.html](reports/portfolio/index.html)
- 项目 PDF [reports/portfolio/project_brief.pdf](reports/portfolio/project_brief.pdf)
- 六主题 Tableau 入口 [reports/phase7/index.html](reports/phase7/index.html)
- 面试问答 [reports/phase8/interview_qa.md](reports/phase8/interview_qa.md)

## 技术栈

Python、DataX、MySQL、HDFS、Hive、Spark、YARN、Tableau。

## 复现

```powershell
D:\anaconda\python.exe scripts\build_tableau_data.py
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py
```

核心结果包括商品成交额 R$ 13,181,027.13、经营订单 96,211、买家 93,104 和准时订单 89,672。
