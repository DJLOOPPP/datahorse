# Tableau 复现说明

## 前提

- 本机已安装 Tableau Desktop 2026.3。
- 阶段五产物齐全：`reports/phase5/ads_*.csv`（8 张）、`reports/phase5/checks.json`、`reports/phase5/marts_counts.json`。
- Tableau 工作簿通过相对路径读取 `data/tableau` 下 CSV，因此保持项目目录结构（`reports/phase6/` 与 `data/tableau/` 同级）。

## 自动生成（推荐）

```powershell
D:\anaconda\python.exe scripts\build_tableau_data.py
D:\anaconda\python.exe scripts\build_tableau_theme_workbooks.py
D:\anaconda\python.exe scripts\phase6_make_twb.py
D:\anaconda\python.exe scripts\phase6_check.py
```

生成物：

- `data/tableau/olist_ads_*.csv`、`tableau_sources.csv`、`tableau_data_dictionary.csv`、`validation.json`
- `reports/phase6/workbooks/Olist-Commerce-DW_*.twb`、`manifest.csv`
- `reports/phase6/Olist-Commerce-DW.twb`
- `reports/phase6/validation.json`

## 打开与人工检查

1. 关闭旧的 Tableau 进程，双击或用 `tableau.exe <twb 路径>` 打开：
   - 汇总入口：`reports/phase6/Olist-Commerce-DW.twb`
   - 业务工作簿（4 个）：`reports/phase6/workbooks/Olist-Commerce-DW_overview.twb`（经营总览）、`Olist-Commerce-DW_commercial.twb`（商品类目 + 商家绩效）、`Olist-Commerce-DW_customer.twb`（用户复购 + 支付结构）、`Olist-Commerce-DW_fulfillment.twb`（物流履约）
2. 首次打开会先显示“经营总览”仪表板；检查底部标签栏（根入口 42 个工作表与 6 个仪表板；每个主题 7 个工作表：4 个 KPI 卡 + 3 个图表；合并工作簿含 2 个主题即 14 个工作表 / 2 个仪表板）。
3. 核查 Tableau 日志：`C:\Users\q1327\Documents\我的 Tableau 存储库\日志\log.txt`（当前日志文件名，历史为 `log_*.txt`）中 `end-workspace.open-workbook` 的 `rk` 为 `ok`，并查看 `qp-batch-summary` 无查询错误。
4. 经营总览应为：顶部青绿标题条与 4 个 KPI 卡（商品成交额 R$ 13,181,027.13、成交订单 96,211、月度买家合计 94,930、客单价（加权）137.00）以及 3 张月度趋势图（商品成交额为面积图，订单量与客单价为柱形图）；全窗口去重买家 93,104 在“用户复购”页展示。

## 手工新增工作表的方法

1. 打开任意主题工作簿，数据源已连接到 `data/tableau` 下的 CSV。
2. 日期轴统一用 `order_month_date`（每月 1 日）；金额用 `SUM(goods_amount)`；比率用分子和/分母和，禁止直接 `SUM(ratio)` 或 `AVG(ratio)` 跨维度。
3. 复购口径按 `docs/phase5.md`：月度复购 `SUM(is_repeat_buyer)`；全窗口复购买家用 `COUNTD(IF [is_period_repeat_buyer] = 1 THEN [customer_unique_id] END)`。
4. 手工保存后，原脚本重新生成会覆盖同名 `.twb`；若要做长期定制，请在脚本 `scripts/build_tableau_theme_workbooks.py` 的 `THEMES` 中增加工作表定义，保持可复现。

## 版式样式（参考 viz_.pdf）

- 青绿主色 #0E9FB4 / 强调色 #0A7E90，浅青药丸底 #D8F0F5，浅灰蓝页面底色 #E6EEF0，白色无边框卡片，近黑文字 #13212B；面积图浅青 #7FD5E0 与柱形深青同屏对比；
- 顶部标题条（主题名 + 副标题）、浅青口径药丸、4 个 KPI 卡（白底深色数字）、白卡片图表、底部口径与来源脚注；
- 字体 Microsoft YaHei；排名图默认 Top10（类目点阵 Top12 类目 × 20 个月），图表隐藏默认轴标题；
- 仪表板尺寸 1000x900（根入口为 6 个仪表板，默认第一个最大化）。

## 数据验证

CSV 行数与 `reports/phase5/mysql_validation.json`、`reports/phase5/marts_counts.json` 和 Hive 表一致：20 / 1,241 / 94,930 / 15,938 / 533 / 80 / 99,441 / 188。核心经营额 R$ 13,181,027.13，订单 96,211，窗口去重买家 93,104；`docs/phase6.md` 与 `reports/phase6/validation.json` 记录打开验证与截图。

## 常见问题

- **数据源文件名报错**：确认 CSV 位于 `data/tableau`，且工作簿在 `reports/phase6/` 或 `reports/phase6/workbooks/` 的原始层级。
- **打开后看到空白**：用旧版工作簿会打开最后一个仪表板；当前版仅第一个仪表板窗口设置最大化，默认进入“经营总览”。
- **中文乱码/字段识别错误**：`build_tableau_data.py` 输出 UTF-8 无 BOM，工作簿连接声明 UTF-8；若手工另存 CSV 请保持编码并用标准日期格式（`YYYY-MM-01`）。

