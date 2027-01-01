# Olist Commerce DW 面试问答

## 1. 为什么选择 Olist 项目

Olist 数据覆盖订单、商品、买家、商家、支付、评价和履约，可以同时展示业务建模、批处理、分层数仓、数据质量和 BI 复现能力。

## 2. 数仓分层如何设计

ODS 保留原始数据，DWD 统一订单、支付、商品和履约明细，DWS 按业务主题聚合，ADS 面向经营总览、类目、用户、商家、履约、支付和对账输出。本批 DWS 9 张、ADS 8 张，HDFS/Hive 库为 `olist_dw`。

## 3. 为什么 ADS 要按主题拆表

每个 Tableau 页面有明确粒度。主题拆表可以减少多事实表直接关联造成的重复计算，也方便指标口径和权限管理。Tableau 数据层再增加 `order_month_date` 并固定金额/比率格式，工作簿不物理连接商品、支付、评价明细。

## 4. 商品成交额如何定义

商品成交额使用 delivered 窗口内订单商品 `price` 汇总，不含运费；全窗口 R$ 13,181,027.13。运费单独保留。

## 5. 准时率如何计算

准时率等于准时订单数除以具备完整履约时间的有效订单数（`SUM(ontime_order_count)/SUM(eligible_order_count)`），全窗口 89,672 / 96,203 = 93.2%。缺少签收时间、承诺时间的订单不进入分母；商家准时率只用单商家且时效有效的订单。

## 6. 为什么用户表使用 customer_unique_id

同一买家可能对应多个订单客户记录（order customer id）。`customer_unique_id` 更适合识别用户和分析复购；全窗口购买人为 93,104 人，不能把月度 `buyer_count` 相加（月度合计 94,930）。

## 7. 复购买家为什么有多个口径

- 月度复购：用户当月成交订单 ≥2（`is_repeat_buyer`），月度合计 1,220 人次，适合看月度趋势。
- 回流/老客：当月有成交且晚于窗口内首购月（`is_returning_buyer`），月度合计 1,826 人次。
- 全窗口复购：窗口内成交订单 ≥2（`is_period_repeat_buyer`），`COUNTD` 去重 = 2,789 人，对应阶段二 K14。三者不能互相替代。

## 8. 支付笔数为什么可能大于订单数

订单可以包含多条支付记录。支付主题保留支付记录粒度，`payment_count` 与 `order_count` 允许不同；支付金额窗口内合计 R$ 15,375,875.44（不是 13,181,027.13 的商品额）。

## 9. 如何验证数据正确性

行数校验、金额对账、主键重复检查、空值检查、多方交叉核对：Spark checks → Hive 表行数 → MySQL `olist_ads` → Tableau CSV → 工作簿 textscan 行数（20/1,241/94,930/15,938/533/80/99,441/188）。验收文件 `reports/phase5/checks.json`、`marts_counts.json`、`mysql_validation.json`、`reports/phase6/validation.json`、`reports/phase7/validation.json`。对账 99,441 单：一致 98,089、金额差异 576、缺商品 775、缺支付 1；差额不是退款。

## 10. Tableau 如何复现

运行 `scripts/build_tableau_data.py` 从阶段五 ADS 生成 `data/tableau` 下 8 张 CSV；`build_tableau_theme_workbooks.py` 生成 6 个主题工作簿，`phase6_make_twb.py` 生成汇总入口。工作簿使用相对路径连接 CSV，无 `.tab` 桥接文件；复制 `reports/phase6/`、`data/tableau/`、`reports/phase5/` 保持层级即可。

## 11. Tableau 比率如何写才正确

- 客单价 `SUM(goods_amount)/SUM(order_count)`，不能 `AVG(avg_order_value)`。
- 跨月类目贡献率 `SUM(goods_amount)/SUM({FIXED [order_month_date] : SUM(goods_amount)})`，不能 `SUM(contribution_rate)`。
- 平均评分 `SUM(score_sum)/SUM(score_count)`，不能 `AVG(avg_score)`；`score_count=0` 返回 NULL。
- 平均配送天数 `SUM(delivery_seconds_sum)/SUM(eligible_order_count)/86400`（下单→签收），不能 `AVG(avg_delivery_days)`。
- 支付占比 `SUM(payment_amount)/SUM({FIXED [order_month_date] : SUM(payment_amount)})`，不能 `SUM(payment_share)`。

## 12. 为什么从桥接文件改成直接连 CSV

早期手写工作簿依赖 `perf_gantt.tab` 等假数据桥接文件，字段与真实业务不一致。修复后删除全部 `.tab` 与旧工作簿，工作簿直接连 `data/tableau/olist_ads_*.csv`，字段、行数、公式可校验；早期手写 XML 仅在 `reports/phase6/archive/` 留档。

## 13. 如果数据量继续增长怎么办

保留 Hive/Parquet 作为仓库存储，ADS 只输出 Tableau 需要的主题汇总。大表使用增量分区、日期过滤和预聚合；Spark 当前环境以 `local[2]` 做正确性验证，真实分布式执行可改 `--master yarn`。尚未实测延迟到达/增量重算与调度。

## 14. 如果指标出现差异怎么办

确认时间范围、订单状态、金额字段、去重键、分母口径，再从 Tableau CSV 回溯 ADS → DWS → DWD → ODS，用对账订单/汇总表定位差异。对账差额保留正负，不自动记作退款。

## 15. 项目中最重要的工程取舍

- 汇总入口便于统一演示，6 个独立工作簿便于逐个复现和定位问题；根工作簿只对第一个仪表板窗口设 `maximized`，避免打开后落到最后一个仪表板。
- 工作簿由脚本生成以保证可复现；当前已参考 viz_.pdf 风格美化并于 2026-12-28 加强对比（高对比青绿标题条与柱形、浅灰蓝页面底上的白色无边框卡片、浅青口径药丸、深色 KPI 数字、浅青面积图、Top N 排名与点阵月度明细），每主题 4 个 KPI 卡 + 3 个图表 + 1 仪表板；地图、热力图、筛选联动等属后续 UI 增强。
- 数据层用 CSV 相对路径而非直连 MySQL：当前实验环境未建长期只读账号，CSV 便于交付；后续可补只读账号直连。
