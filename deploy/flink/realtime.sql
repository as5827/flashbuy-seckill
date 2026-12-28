-- =====================================================================
-- M4 实时运营大屏（Flink SQL）
-- 数据源：Kafka seckill-order（A 侧下单成功后投递的事件）
-- 输出  ：MySQL rt_gmv_1m（1 分钟窗口 GMV / 单量）
--         MySQL rt_top_sku_5m（5 分钟窗口 SKU 热榜）
--
-- 两个实现细节（都是踩坑后的结论）：
--   1) 消息体是驼峰字段（orderNo/skuId/amount…），而 Flink SQL 的列名会被
--      转成小写，用 JSON format 直接映射会导致字段全部为 null（金额为 0、
--      sku 为 null，窗口还迟迟不触发）。这里改成 format=raw + JSON_VALUE
--      按路径显式取值，不依赖字段名大小写。
--   2) 事件的 ts 字段来自业务侧，历史数据回放时事件时间与当前时间差距很大，
--      用事件时间窗口会长时间不触发。运营大屏要的是"现在这批流量卖得怎么样"，
--      所以用处理时间（PROCTIME）窗口，1 分钟即可见结果。
--
-- 提交  ：docker compose -f deploy/docker-compose.stream.yml --profile submit \
--             run --rm sql-client -f /sql/realtime.sql
-- =====================================================================

SET 'pipeline.name' = 'flashbuy-realtime-dashboard';
SET 'table.local-time-zone' = 'Asia/Shanghai';
SET 'execution.checkpointing.interval' = '30s';

-- ------------------------- 源表 1：GMV 作业 -------------------------
-- 两个作业各用一个消费组，避免抢同一 group 的分区导致 GMV 算少
CREATE TABLE src_order_gmv (
  payload STRING,
  pt  AS PROCTIME()
) WITH (
  'connector' = 'kafka',
  'topic' = 'seckill-order',
  'properties.bootstrap.servers' = 'fb-kafka:9092',
  'properties.group.id' = 'flink-rt-gmv',
  'scan.startup.mode' = 'latest-offset',
  'format' = 'raw'
);

-- ------------------------- 源表 2：热榜作业 -------------------------
CREATE TABLE src_order_top (
  payload STRING,
  pt  AS PROCTIME()
) WITH (
  'connector' = 'kafka',
  'topic' = 'seckill-order',
  'properties.bootstrap.servers' = 'fb-kafka:9092',
  'properties.group.id' = 'flink-rt-top',
  'scan.startup.mode' = 'latest-offset',
  'format' = 'raw'
);

-- ------------------------- 结果表：1 分钟 GMV -------------------------
CREATE TABLE sink_gmv_1m (
  -- MySQL 方言不支持 TIMESTAMP_LTZ，统一转成不带时区的 TIMESTAMP(3)
  window_end  TIMESTAMP(3),
  gmv         DECIMAL(16, 2),
  paid_orders BIGINT,
  PRIMARY KEY (window_end) NOT ENFORCED
) WITH (
  'connector' = 'jdbc',
  'url' = 'jdbc:mysql://fb-mysql-master:3306/seckill?serverTimezone=Asia/Shanghai&useUnicode=true&characterEncoding=utf8',
  'table-name' = 'rt_gmv_1m',
  'username' = 'root',
  'password' = 'flashbuy123'
);

-- ------------------------- 结果表：5 分钟 SKU 热榜 -------------------------
CREATE TABLE sink_top_sku_5m (
  window_end  TIMESTAMP(3),
  sku_id      BIGINT,
  category    STRING,
  order_cnt   BIGINT,
  gmv         DECIMAL(16, 2),
  PRIMARY KEY (window_end, sku_id) NOT ENFORCED
) WITH (
  'connector' = 'jdbc',
  'url' = 'jdbc:mysql://fb-mysql-master:3306/seckill?serverTimezone=Asia/Shanghai&useUnicode=true&characterEncoding=utf8',
  'table-name' = 'rt_top_sku_5m',
  'username' = 'root',
  'password' = 'flashbuy123'
);

-- ------------------------- 作业 1：实时 GMV -------------------------
INSERT INTO sink_gmv_1m
SELECT
  CAST(TUMBLE_END(pt, INTERVAL '1' MINUTE) AS TIMESTAMP(3)) AS window_end,
  CAST(SUM(amount) AS DECIMAL(16, 2))                       AS gmv,
  COUNT(*)                                                  AS paid_orders
FROM (
  SELECT pt, CAST(JSON_VALUE(payload, '$.amount') AS DOUBLE) AS amount
  FROM src_order_gmv
)
GROUP BY TUMBLE(pt, INTERVAL '1' MINUTE);

-- ------------------------- 作业 2：SKU 热榜（5 分钟） -------------------------
INSERT INTO sink_top_sku_5m
SELECT
  CAST(TUMBLE_END(pt, INTERVAL '5' MINUTE) AS TIMESTAMP(3)) AS window_end,
  sku_id                                                    AS sku_id,
  MAX(category)                                             AS category,
  COUNT(*)                                                  AS order_cnt,
  CAST(SUM(amount) AS DECIMAL(16, 2))                       AS gmv
FROM (
  SELECT pt,
         CAST(JSON_VALUE(payload, '$.skuId') AS BIGINT)  AS sku_id,
         JSON_VALUE(payload, '$.category')               AS category,
         CAST(JSON_VALUE(payload, '$.amount') AS DOUBLE) AS amount
  FROM src_order_top
)
GROUP BY TUMBLE(pt, INTERVAL '5' MINUTE), sku_id;
