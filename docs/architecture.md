# 整体架构

![Olist 电商经营分析数仓整体架构图](architecture.png)

> 架构图由 `scripts/make_architecture.py` 生成，产物为 `docs/architecture.png`（2720×1615）。

## 端到端数据流

```mermaid
flowchart TD
    A["data/raw · 9 个原始 CSV"] --> B["MySQL olist_biz · biz01<br/>DataX 批量装载 9 张原始表"]
    B --> C["HDFS ODS / DWD<br/>/user/hadoop/olist4/load_20261227_020058 · 20 张表<br/>Spark DWD 建模 · Hive olist_dw"]
    C --> D["DWS / ADS<br/>PySpark local[2] 聚合 · 9 DWS + 8 ADS<br/>HDFS marts_20261227 · Hive olist_dw 登记 17 张"]
    D --> E["MySQL olist_ads · 8 张 ADS 展示表<br/>schema.py 生成 DDL → load_ads.py 导入"]
    E --> F["data/tableau · 8 张 CSV<br/>UTF-8 无 BOM · 含 order_month_date"]
    F --> G["Tableau 2026.3<br/>根入口（6 数据源 / 42 工作表 / 6 仪表板）<br/>4 个业务工作簿（各 1 / 7 / 1）"]
    G --> H["reports/phase6/screenshots · 7 张截图<br/>reports/phase6/index.html"]
```

## 分层职责

| 层 | 产物 | 关键脚本 | 校验/证据 |
|---|---|---|---|
| 原始数据 | `data/raw` 9 个 CSV | `scripts/profile_olist.py` | `reports/index.html`、`reports/phase2/audit.json` |
| 业务库 | MySQL `olist_biz`（biz01） | `scripts/local_rehearsal.ps1`、`scripts/build_phase3.py` | `reports/phase3/*.json` |
| 明细数仓 | HDFS `load_20261227_020058` 20 张 ODS/DWD、Hive `olist_dw` | `scripts/phase4/`、`scripts/phase3` 装载 | `reports/phase4/validation.json` |
| 汇总层 | 9 张 DWS + 8 张 ADS，HDFS `marts_20261227` | `scripts/phase5_build_ads.py`、`scripts/phase5/spark_dws_ads.py` | `reports/phase5/marts_counts.json` |
| 展示库 | MySQL `olist_ads` 8 张表 | `scripts/phase5/schema.py`、`scripts/phase5/load_ads.py` | `reports/phase5/mysql_validation.json` |
| Tableau 数据层 | `data/tableau` 8 CSV + 字典 + `validation.json` | `scripts/build_tableau_data.py` | `scripts/phase7_validate.py` |
| 可视化 | 根入口 + 4 个业务工作簿、7 张截图 | `scripts/build_tableau_theme_workbooks.py`、`scripts/phase6_make_twb.py` | `scripts/phase6_check.py`、`reports/phase6/validation.json` |
| 项目治理 | 架构图、一键校验 | `scripts/make_architecture.py`、`scripts/run_checks.py` | `scripts/run_checks.py` 输出 |

## 运行环境

| 位置 | 组件 | 说明 |
|---|---|---|
| Windows 本机 | Python 3 / 脚本编排 | Spark 提交、CSV 回传、Tableau 工作簿生成与截图 |
| biz01 `192.168.46.148` | MySQL 5.7 | `olist_biz` 原始业务库、`olist_ads` 展示库 |
| hadoop01 / hadoop02 / hadoop03 | HDFS / YARN | HDFS 根 `/user/hadoop/olist4`，NameNode `8020`，ResourceManager `8088` |
| hadoop03 | Spark 3.0.0 / Hive | Spark `local[2]` 跑汇总层；Hive Metastore `9083`、HiveServer2 `10000` |

## 一键校验

```powershell
D:\anaconda\python.exe scripts\run_checks.py
```

覆盖：Python 语法（ast，不生成 `__pycache__`）→ 阶段六工作簿结构与数据源 → 阶段七数据层一致性 → JSON 可解析 → HTML 本地链接 → Markdown 相对链接 → 7 张截图存在且分辨率 ≥ 2000×1000。

## 边界与约定

- 源数据为静态快照，不含调度、真实增量 / CDC 与 SLA 实测。
- 默认经营窗口：`2017-01` 至 `2018-08` 下单且最终状态 `delivered`；财务对账为全历史全状态。
- 下单时间为源墙壁时间，不做时区换算；金额单位为 R$。
- Tableau 连接 `data/tableau` 的 CSV，不直连 MySQL；阶段七设计中的地图、热力图、双轴联动、月份筛选器与跨页跳转尚未全部实现。

