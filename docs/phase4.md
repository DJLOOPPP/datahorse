# Olist 第四阶段运行手册

## 分层与范围

本次输入为 olist_biz 的一次静态全量副本。业务表时间和本批加载时间分别保留。数据不含变更日志，各表按次序独立读取，适用于本次无上游写入的环境。未来上游允许并发写入时，需统一抽取截止点或在一致性快照上运行。这里不声称实现了 CDC、真实历史拉链或每日增量。

- HDFS 项目目录为 /user/hadoop/olist4。test_ 前缀是百单联调样本，raw_ 是 DataX 落地，load_ 是 Spark 写出的版本。每次运行保留独立路径，失败版本不会被本次 Hive 发布脚本引用。全量历史覆盖多个业务年月，不把批次日期当作下单日期。
- ODS 对应 MySQL 九张源表。DataX 抽取文本前对 VARCHAR、TEXT 做 HEX 编码，数值与时间传输为字符串，空值使用独立标志。ODS 在 Spark 中解码 UTF-8 并恢复整型、时间戳与 DECIMAL。原始业务 ID 和邮编保留字符串。评价与地理数据保留原有 source_row。
- DIM 和 ODS 用 batch_id 区分数据批次。仓库按本次版本登记为 Hive 外部表，底层为 Snappy Parquet。DWD 按源下单月份 order_month 分区，支付表无交易时刻，订单下单月仅作为分析归属。静态小数据用单个写分区减少小文件，分布式执行与高并行扩展性须区分。扩大数据量时应按分区字节数设置写入并行度。
- 时间节点按原始墙上时间保存；为与集群默认时区一致，Spark 使用 Asia/Shanghai 读写无时区值，未将巴西订单当成北京时间做时差换算。履约按源日期判断，承诺日当天仍算准时。
- 计价字段以 BRL 保存，差额为支付减应核，汇总核验转整数分。未提供退款流水，差额不能推断为退款。履约和对账保留所有状态，分析层按需筛选 delivered。

## 五张维度表

|表|业务键|规则|
|---|---|---|
|dim_date|calendar_date|2016 至 2019 完整日历，覆盖本批订单日期|
|dim_customer|customer_id|每个客户记录一行，跨订单人数使用 customer_unique_id|
|dim_seller|seller_id|保留商家州，与客户州区分|
|dim_product|product_id|类目英文翻译缺失则回退葡语，原始类目缺失归未分类|
|dim_zip|state_code + zip_prefix|按州和邮编合并地址，输出样本数和经纬度近似中位数，不能当成精确收货地点|

## 六张明细表

|表|粒度|规则|
|---|---|---|
|dwd_order|订单号|关联客户及下单日期，保留原始状态与物流时间|
|dwd_order_item|订单号 × 商品序号|商品和商家归属到每一件，保留商品价与运费|
|dwd_payment|订单号 × 支付序号|保留支付方式、分期与支付金额，不复制到商品行|
|dwd_review|源评价逻辑行号|原始评价全部保留，每单按回答时间、创建时间降序，再按评价号、评分、源行号升序确定代表评分|
|dwd_reconciliation|订单号|商品和支付各自先按订单汇总，再左连完整订单集合，缺一侧时差额留空|
|dwd_fulfillment|订单号|履约累积快照的当前版本，汇集时间节点与代表评分；只有单商家订单有 single_seller_id|

## 可复现步骤

使用 PowerShell，工作目录为 Olist-Commerce-DW。运行前确认当前 VM 状态、SSH 主机身份和可用内存。不要在已有库重复执行首次发布。所有脚本及参数均在本项目内，访问凭据不写入项目配置。

1. 启动 biz01、hadoop01、hadoop03。确认 MySQL 和 hadoop 账号可用，现有 hadoop01 与 hadoop03 的 HDFS 守护进程尚未启动时执行 lab.py。该脚本启动 NameNode 和两个 DataNode 并等待安全模式正常退出。默认副本数为 3，加载后需让第三个节点上线补足副本。
2. 临时读取账号由 extract.py 建立，仅允许 192.168.46.147，权限限定为 olist_biz 的 SELECT，要求加密连接。运行结束在 finally 中删除账号。JDBC 显式使用 TLS 1.2，当前实验配置未校验服务端证书身份，只用于本机隔离的实验网络。部署到共享环境前应配置可信证书并启用校验。若宿主机异常终止，需检查该批临时账号是否回收。
3. 先执行 sample 再执行 all。两次均会新建批次。sql/phase4/datax 中 JSON 是脱敏模板，作业通过脚本注入本次临时参数，不可直接作为含账号的作业文件运行。

~~~powershell
$env:OLIST_IDENTITY = Read-Host '输入已授权的集群 SSH 身份文件路径'
D:\anaconda\python.exe scripts/phase4/lab.py
D:\anaconda\python.exe scripts/phase4/extract.py sample
D:\anaconda\python.exe scripts/phase4/extract.py all
~~~

4. 内存紧张时按批切换节点。停止空闲 Hive 服务，关闭 biz01 后等待 VMware 完成关机，再启动 hadoop02 与该机 DataNode。使用原集群 root 启动 YARN。核实 hdfs dfsadmin -report 和 yarn node -list 后执行下列命令。构建程序使用 Spark SQL 临时视图进行计算，每张表写入后均从 HDFS 重新读取。Java 运行器将 ods.sql 与 model.sql 内的 CREATE TABLE ... AS 名称映射为独立物理路径。发布 Hive 元数据使用自动生成的 hive.sql。
 
~~~powershell
D:\anaconda\python.exe scripts/phase4/build.py yarn
D:\anaconda\python.exe scripts/phase4/check.py
~~~

5. 独立基准来自 reports/phase3/mysql_check.json、reports/phase2/preview.json 和第一阶段两份订单清单。check.py 在比对通过后才生成 hive.sql。可离线重跑 check.py 解析已保存的作业日志；它本身不触发集群重算。
6. 在三副本检查后正常停 YARN，必要时关停 hadoop02，重新启动 biz01。确认业务机 MySQL、Hive Metastore 和 HiveServer2 均可用后，以 hadoop 身份通过 Beeline 登记外部表。首次发布用 hive.py publish。后续对现有表只用 hive.py check。重新构建到新路径不会自动替换在线版，切换版本需要另行校验与发布。
~~~
D:\anaconda\python.exe scripts/phase4/hive.py check
~~~

## 排障记录

- DataX 的旧版 MySQL 驱动首次握手失败。核实服务端支持后为该作业显式指定 TLS 1.2，真实样本与全量分别验收。
- hadoop02 启动时 VMware 日志报告 VMnet8 设备连接失败。使用正常关机、重新启动恢复原网卡，未修改 SSH 主机校验规则。
- Spark 3.0.0 为不带 Hadoop 的发行包。Parquet 写入时出现 org.codehaus.jackson 类未找到。仅通过 --jars 上传文件仍有类加载问题，因此在对应作业显式指定 driver 与 executor 的类路径。未改集群软件安装目录。

## 本次执行与核验补充

- 本轮先由两个节点承接抽取，三节点注册成功后确认缺块和副本不足均为零。受宿主机内存限制，最终 Spark on YARN 任务使用 hadoop01、hadoop03，单执行器、单核。Hadoop 版本 3.4.3、Spark 3.0.0。该配置用于验证正确性，不表示大规模吞吐能力。
- 第一次构建日期维度时，Spark 3.0 的 ANSI 解析模式不能解析 year 函数，最后按默认 SQL 模式运行。为检查非严格转换，额外将全部 54 个 ODS 字段（含两个 source_row）与原始文件精确空值数逐列比较。第一阶段 fields.csv 的空白数包含纯空白字符串。此次按实际入库规则分别处理：CSV 零长度转 NULL，非空但全空白的 2 个评价标题及 27 条正文原样保留。
- 仅看 YARN Final-State 不能证明客户端驱动执行成功。验收同时要求 spark-submit 进程退出码、COMPLETED 完成标记、全部表分区回读、check.py 对账以及 Beeline 实查。失败作业在独立 HDFS 路径保留排障，不登记入 Hive，不计入正式数据量。
- 本次脚本先用 check.py 对比 20 张表、20 个单月和整个经营窗口、1,615 笔特别关注订单，再用 backup.py 对本地 Parquet 与 CSV 按全部订单号排序后检查状态、商品额、运费、支付额及空值；按源逻辑行号逐条比对评价标题及正文。未把每列空值统计等同于全字段逐字节对比。
- data/warehouse 下的版本目录保存 Parquet 副本。reports/phase4/parquet_files.csv 可查每个文件的 SHA-256、行数和分区。order_details.csv 为便于本地验收的订单级数据，取 DWD 金额、履约和评分，补入源下单时间原文。delay_days 负数为提前，eligible=0 代表不纳入准时率。使用 PyArrow 直接读 Parquet 的 INT96 时间戳时需要按 UTC 解释后转到 Asia/Shanghai 恢复本次 Spark 使用的原始墙上时间。CSV 下单时间可直接对照。
另用 scripts/phase4/check_times.py 对照原 CSV，验证全部订单的下单、审批、承运、签收及承诺时间，包括缺失时间。运行目录为项目根目录。
