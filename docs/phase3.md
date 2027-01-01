# 第三阶段｜业务库与实验集群运行记录

## 交付范围

业务库位于 biz01（192.168.46.148）的 MySQL 5.7.44，库名 olist_biz。MySQL 8.0.46 在 Windows 项目目录 .runtime 中另有本地复核副本，仅用共享内存，不监听 TCP，不更改原 Windows MySQL80 服务。两个环境的核验结果相同。正式查询以 biz01 为准。请勿分发 .runtime，副本登录材料绑定创建它的 Windows 账户。

数据是本批原始 CSV 的静态业务库镜像。没有伪造历史增量、退款或支付时间。本阶段没有创建 Hive 业务表，原有 Hive 库未变更。

## 表结构和导入

- sql/phase3/01_schema.sql 使用 InnoDB、utf8mb4_bin 和严格类型，兼容本次测试的 5.7 与 8.0。订单、客户、商品、商家用源 ID；商品和支付使用订单号与行序号联合主键。评价和地理数据按文件内逻辑记录次序补 source_row，从 1 开始，保留完全重复行，跨文件版本不可当稳定业务键。类目翻译按原始类目唯一。
- 保留 products 原始拼写 lenght 以便追溯。邮编用 CHAR(5)，空字段转 NULL，时间不转换时区。金额为 DECIMAL(14,2)，经纬度保留 20 位小数。Python CSV 解析器保留评论内的引号、逗号和换行；对特殊字符使用十六进制字面量。
- 导入前用第一阶段 SHA-256 确认输入版本。通过 SSH 向 biz01 本机 MySQL 客户端分批提交，每批最多 1000 行，每表独立事务。未修改 MySQL 网络授权，未启用全局 LOCAL INFILE。该脚本为一次性装载器，不含 DROP 或 TRUNCATE。已有同名库时建库会失败。中途失败可能已有部分表提交，先检查失败原因和已装表，不能用重复执行 load 修复。
- SQL 02_check.sql 对比 9 个行数、6 个关联缺失数、6 个全量对账数、21 个时间范围各 8 个指标，共 189 项。全量按 99,441 单计算，经营口径按 2017-01 至 2018-08 下单且最终状态 delivered 计算。金额统一转成整数分核对。
- SQL 03_order_detail.sql 逐笔匹配异常订单与多明细多支付订单的并集，比较两边行数与两边金额。1,352 笔异常、275 笔多明细多支付，其中 12 笔重合，去重后 1,615 笔。未执行每个字段的逐字节回读。

## 复核命令

从项目根目录用 PowerShell 运行。私钥由操作者指定路径，项目不保存密钥或口令。正式库已存在，通常只执行 check。登录配置 olist 位于 biz01 的 root 用户环境。

```powershell
$identity = Read-Host '输入已授权的集群 SSH 密钥路径'
D:\anaconda\python.exe scripts/phase3_mysql.py preflight
D:\anaconda\python.exe scripts/phase3_mysql.py check --ssh root@192.168.46.148 --identity $identity --login-path olist
# 仅在全新、尚无 olist_biz 的环境首次建库时，将上行 check 改为 load。
# 不开虚拟机也可检查项目内已导入的 Windows 副本
./scripts/local_rehearsal.ps1 check
```

## 集群联调与排障

|节点|地址|核验内容|
|---|---|---|
|biz01|192.168.46.148|5.7.44，客户端 /export/server/mysql/bin/mysql，登录路径 olist，3306|
|hadoop01|192.168.46.145|Hadoop 3.4.3，NameNode、ResourceManager、DataNode、NodeManager|
|hadoop02|192.168.46.146|Hadoop 3.4.3，SecondaryNameNode 启动脚本，DataNode、NodeManager|
|hadoop03|192.168.46.147|DataNode、NodeManager、Hive 3.1.2、Spark 3.0.0、DataX 3.0|

1. Windows 默认 SSH 身份不可用，改用已指定的集群身份。biz01 非交互环境的 PATH 不含 mysql，导入器改用完整路径。Windows MySQL 本地副本改以相对路径加载临时客户端文件，避免含中文的绝对路径解析问题。
2. 已有 Hadoop 启动脚本要求 root。四机启动后在 hadoop01 的 root 登录环境执行 start-dfs.sh，再执行 start-yarn.sh。首次报告仍在安全模式，等待后自动退出。核验 hdfs dfsadmin -report、hdfs dfsadmin -safemode get、yarn node -list。三个 DataNode 存活、缺失块为 0、三个 NodeManager 为 RUNNING。无运行中 YARN 应用。未格式化 HDFS。
3. 宿主机约 31.3 GiB 物理内存，四台配置合计 21 GiB。本轮开机前剩余约 9.4 GiB，联调时最低观测不足 0.5 GiB。按 stop-yarn.sh、stop-dfs.sh 顺序释放资源，关停 hadoop02。后续若要跑分布式作业，应先腾出宿主机内存再启动全量集群。
4. HiveServer2 服务显示 active 时端口 10000 仍拒绝连接。保留 biz01，在 hadoop01 单独启动 NameNode 和 DataNode，在 hadoop03 单独启动 DataNode。安全模式自然退出，2 个存活节点、0 缺失块。重启 hive-server2，实际等端口就绪后用 hadoop 账号 Beeline 查询，SELECT 42 和 SELECT 2+3 分别返回 42 和 5，SHOW DATABASES 成功。引擎配置为 spark。未修改全局配置或强制退出安全模式。两节点仅用于复查，不作为三节点验收证据。
5. hadoop03 可连接 biz01:3306，mysqlreader 和 hdfswriter 插件目录存在。scripts/phase3_smoke.py 用 biz01 本机客户端生成一行支付统计，经 SSH 传到 hadoop03 的临时文件，DataX txtfilereader → streamwriter 读取一行、失败零行；Spark local[1] 用 JavaWordCount 读取同一内容。可用下方命令复测，脚本将生成新的临时样本和项目测试日志。

```powershell
D:\anaconda\python.exe scripts/phase3_smoke.py --identity $identity
```

## 留给第四阶段的验证

本阶段未运行 DataX 的 MySQL → HDFS 全表同步，也未提交 Spark on YARN 业务计算。下一阶段需要单独的最小权限读取账号、HDFS 目标目录、同步任务及分区校验。Hive 常量查询只能验证连接和简单查询，不能证明 Hive on Spark 执行链已成功。日志有多 SLF4J 绑定警告，Hive 日志曾见 TezConfiguration 缺类信息；现用引擎为 Spark，未据此修改依赖。务必以小样本读取、写入和聚合结果为准。
