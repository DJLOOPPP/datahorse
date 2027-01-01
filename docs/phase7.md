# 第七阶段总结

## 已完成

- 四个业务工作簿与汇总入口直接连接 `data/tableau` 的真实 ADS CSV，已删除全部桥接 `.tab`/旧工作簿。
- 工作簿 XML 结构、内部数据源和相对路径由 `scripts/phase6_check.py`、`scripts/phase7_validate.py` 校验；CSV 行数与阶段五/Hive/MySQL 四方一致。
- 四个业务工作簿与汇总入口均已在 Tableau Desktop 2026.3 打开验证（open-workbook rk=ok），四个业务工作簿与汇总入口共 7 张实测截图留档。
- 指标目录、制作步骤、血缘说明、运行手册和验收清单已按真实口径重写：去除 `AVG(avg_order_value)`、`AVG(avg_score)`、`SUM(contribution_rate)` 等错误写法，改为金额加权或 `COUNTD` 定义；补充三种复购口径。
- 四个业务主题仪表板已参考 `viz_.pdf` 风格美化，并于 2026-12-28 加强对比：高对比青绿标题条与柱形、浅灰蓝页面底上的白色无边框卡片、浅青口径药丸、深色 KPI 数字、浅青面积图与深青柱形对比、Top N 排名、点阵月度明细与底部口径/来源脚注；根入口 42 个工作表（每主题 7 个：4 个 KPI 卡 + 3 个图表）。
- 阶段五/六/七的 JSON 验收文件由脚本重新生成：`reports/phase5/mysql_validation.json`、`reports/phase6/validation.json`、`reports/phase7/validation.json`。
- 浏览器看板 `reports/tableau/index.html` 已与 Tableau 统一为同一套高对比青绿风格；交互已补齐并修复：四页签、月份筛选与重置、趋势节点点击/键盘联动、筛选状态胶囊同步、渲染竞态守卫，排行榜候选集与 Tableau Top N 口径对齐；`scripts/browser_e2e.py`（Edge headless + CDP）全量 PASS，截图见 `reports/tableau/screenshots/`。

## 当前交付入口

- 项目入口：`reports/phase7/index.html`
- 浏览器看板：`reports/tableau/index.html`（交互式四个主题页，与 Tableau 统一青绿风格，GitHub Pages 同步发布）
- 四个业务工作簿：`reports/phase6/workbooks/`（overview / commercial / customer / fulfillment 分组）
- 汇总入口：`reports/phase6/Olist-Commerce-DW.twb`
- Tableau 数据层：`data/tableau/`
- 制作步骤与正确公式：`docs/phase7_tableau_build_steps.md`
- 指标血缘：`docs/phase7_metric_lineage.md`
- 指标目录：`reports/phase7/kpi_catalog.csv`
- 验收清单：`reports/phase7/dashboard_acceptance.csv`
- 运行手册：`reports/phase7/runbook.md`

## 验收命令

```powershell
D:\anaconda\python.exe scripts\phase6_check.py
D:\anaconda\python.exe scripts\phase7_validate.py
D:\anaconda\python.exe scripts\browser_e2e.py
```

`phase6_check.py` 校验根工作簿 6 数据源 / 42 工作表 / 6 仪表板、4 个分组业务工作簿（overview 与 fulfillment 各 1 数据源 / 7 工作表 / 1 仪表板，commercial 与 customer 各 2 数据源 / 14 工作表 / 2 仪表板，每个主题 4 个 KPI 卡 + 3 个图表）、CSV 存在性、行数与核心校验值；`phase7_validate.py` 校验 UTF-8 无 BOM、表头（含 `order_month_date`）、行数、工作簿→CSV 映射（按分组）与无桥接引用。

## 尚未完成 / 下一步

- 四个业务主题仪表板已按 `viz_.pdf` 风格完成首轮美化并于 2026-12-28 加强对比（各 7 个工作表：4 个 KPI 卡 + 3 个图表；1 个仪表板），已实现高对比青绿主题、KPI 卡顶栏、Top N 排名与点阵月度明细；阶段二设计中的地图、Cohort 热力图、Tableau 内月份筛选器联动、跨页跳转、对账主题工作簿尚未实现，可按 `docs/phase7_tableau_build_steps.md` 继续扩展。
- 四个业务工作簿与汇总入口均已打开、通过日志/查询校验并逐页截图（7 张，见 `reports/phase6/screenshots/`）。
- 无调度、无真实增量/延迟到达重算验证；`data/tableau` 为全量重建。
- 未创建长期 Tableau 只读 MySQL 账号；工作簿使用 CSV 而非直连 MySQL。
- 修复期间的临时探查脚本已清理。


