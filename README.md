# 闪电购 FlashBuy · 高并发秒杀订单系统

基于异构混合存储的高并发秒杀订单系统 —— 《大数据存储实践》课程设计（2026-2027 学年第 1 学期）。

业务外壳是跨境电商「限时闪购」：每周五 20:00 开启一场闪购，20 个爆款 SKU、每个库存 100–300 件，瞬时涌入数万请求；日常时段为普通下单流量。

> 本项目不做电商后台管理系统，它围绕「大数据存储」这一核心命题，解决三类真实存储问题：异构数据存储、海量数据存储、高并发读写。

## 核心目标

| 维度 | 目标 |
| --- | --- |
| 并发 | 秒杀峰值 QPS ≥ 5000，Kafka 削峰 + Redis 热点拦截 + 冷数据下沉 Hive |
| 数据量 | 约 970 万条业务记录 + 原始日志，单机多副本约 40–60 GB |
| 正确性 | 不超卖、不丢单、下单可追溯、事后可对账、活动后可出报表 |

设计取舍：不做「每个库存一份全量数据」，每个存储只存它唯一擅长的子集；Hive 不与 MySQL 比延迟，其价值是隔离在线库、全量扫描、低成本副本；倾斜不是 bug 而是设计输入，热点 Key、单调键、大 value 三种倾斜显式建模，并做均匀 vs 倾斜对比实验。

## 功能模块

- **M1 秒杀下单（核心链路）**：Redis 原子扣减 → Kafka 削峰 → MySQL 落单 → Mongo 写快照，防超卖、幂等、最终一致。
- **M2 商品检索**：Redis 缓存 + Elasticsearch 多维检索 + MySQL/MongoDB 详情拼装。
- **M3 最终一致与对账**：以 MySQL 为基准，比对 Redis、Kafka、Mongo，输出差异并自动补偿。
- **M4 实时运营大屏**：Kafka → Flink 实时窗口聚合，实时 GMV、库存水位、TOP10 榜单。
- **M5 数仓报表 + 热度预测（加分）**：Hive/Spark 数仓分层 + LightGBM 热度预测，离线训练 → 在线生效闭环。

## 技术架构

- **在线链路**：MySQL 8.0（主从半同步）+ Redis 7.2 Cluster + Kafka 3.7 KRaft + MongoDB 7.0 分片 + Elasticsearch 8
- **离线链路**：HDFS + Hive 3.1（数仓分层）
- **流计算**：Flink 1.18
- **ML**：Python + LightGBM
- **语言分工**：Java 17 + Spring Boot 3（秒杀核心、库存、订单、压测接口）；Python 3.11（数据生成清洗、PySpark ETL、Flink SQL、ML 训练、对账脚本）

### 存储分工

| 存储 | 定位 |
| --- | --- |
| MySQL 8.0 | 强一致基准与幂等闸门（订单、明细、对账基准） |
| Redis 7.2 | 微秒级原子扣减与热点拦截（库存计数、令牌、缓存、限流） |
| Kafka 3.7 | 削峰填谷与事件扇出（可重放、多下游消费） |
| MongoDB 7.0 | 变长嵌套文档与大 value 容器（订单快照、商品详情） |
| Elasticsearch 8 | 全文检索与聚合榜单（倒排索引） |
| HDFS + Hive | 列式全量分析与在线库隔离（数仓分层、低成本冷存） |

## 数据方案

以 Kaggle Olist 巴西电商真实数据为维度底座，参数化扩展生成约 970 万条业务记录：订单 200 万 / 订单明细 450 万 / 行为日志 250 万 / 维度数据 70 万。
倾斜建模：热点 Key（Zipf 幂律 α≈1.2）、单调键（order_no 时间戳递增）、大 value（快照 200B~200KB）。

## 实验方案

- **E1 基线压测**：梯度并发下的 TPS、P50/P99、错误率、超卖数（必须为 0）
- **E2 均匀 vs 倾斜对比**：同一数据切换分区/请求分布策略
- **E3 降级演练**：Redis、Mongo、Kafka、Flink 四类故障下的降级与恢复
- **E4 故障演练对应分布式协议**：Kafka Raft 选举、Redis Gossip 传播、MySQL 半同步退化
- **E5 调优前后对比**：Lua 扣减、批量落库、分片键、数仓分区压缩

## 目录规划

```text
flashbuy-seckill/
├─ seckill-java/      # 【A】Java 17 + Spring Boot 3：秒杀核心、库存、订单、对账、压测接口
├─ flashbuy-python/   # 【B】Python 3.11：Flink SQL、PySpark ETL、ML 训练、前端页面
├─ data-gen/          # 【B】Olist → 980 万条数据的生成与校验脚本
├─ deploy/            # 【B】Docker Compose 编排、各中间件配置、DDL、导入脚本
├─ docs/              # 共同：report/（A-设计篇、B-数据篇）、bench/（压测原始数据）、img/
└─ README.md
```

> 目录所有权约定：只改自己负责的目录，唯一重叠区 `docs/report/` 按文件拆分到人。
> 980 万条生成数据不入库（快照 5.7GB），由 `data-gen/gen_data.py` 一条命令复现。

## 团队分工

- **成员 A（Java / 在线链路）**：秒杀服务（限流、幂等、Lua 扣减、Kafka、MySQL 落库）、对账调度；次责埋点与压测脚本。
- **成员 B（Python / 数据链路）**：数据生成清洗、Mongo 分片与快照、Flink SQL、Hive/Spark、ML、ES 索引；次责前端大屏。
- **共同**：Compose 编排与调优、压测执行、降级/故障演练、报告撰写。

## 协作约定

- 主分支 `main` 受保护（禁止直接 push），一律走 `feature/*` 分支 + Pull Request，至少 1 人 Review 后合并。
- 分支命名：`feature/m1-seckill`、`fix/redis-deduct`、`docs/report`。
- 提交信息：`feat(seckill): 新增 Lua 原子扣减` / `fix(order): 修复幂等键冲突`。
- 不提交：本地配置、密钥、数据集原始文件、模型权重、构建产物（见 `.gitignore`）。

## 预期成果

可复现的秒杀订单系统（Docker Compose 一键启停，32G 内存全量运行、16G 降级运行），覆盖全部必做项、2 人组追加项与三项加分项，产出 25 页左右课程设计报告 + 压测/演练原始日志 + 架构图与数据流图。
