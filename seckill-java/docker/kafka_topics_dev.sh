#!/bin/bash
# =====================================================================
# 【A 侧开发用】Kafka 单节点 topic 初始化（rf=1）
# 与 B 的 deploy/ddl/kafka_topics.sh 的区别：这里是单 broker，副本因子只能为 1。
# 等 B 的三节点 KRaft 就绪后，改用 B 的脚本（rf=3 + min.insync.replicas=2）做 E4 实验。
#
# 用法：docker exec fb-kafka bash /dev/stdin < seckill-java/docker/kafka_topics_dev.sh
# =====================================================================
set -e
BS=fb-kafka:9092
KT=/opt/kafka/bin/kafka-topics.sh

# 秒杀订单主 topic：12 分区，key=skuId 保证同 SKU 有序
$KT --bootstrap-server $BS --create --if-not-exists \
  --topic seckill-order --partitions 12 --replication-factor 1 \
  --config retention.ms=604800000

# 死信队列：消费重试 3 次仍失败的订单进这里，供人工/对账补偿
$KT --bootstrap-server $BS --create --if-not-exists \
  --topic seckill-order-dlq --partitions 3 --replication-factor 1

# 行为日志：供 B 的 Flink / HDFS 两路消费
$KT --bootstrap-server $BS --create --if-not-exists \
  --topic user-behavior --partitions 12 --replication-factor 1 \
  --config retention.ms=604800000

# 异常流量告警
$KT --bootstrap-server $BS --create --if-not-exists \
  --topic seckill-alert --partitions 6 --replication-factor 1

$KT --bootstrap-server $BS --list
