#!/bin/bash
# =====================================================================
# HDFS 单容器初始化：格式化 → 起 NN/DN → 等安全模式退出 → 建数仓目录
# 幂等：已经有 current/VERSION 就跳过格式化，重启容器不会丢数据
# =====================================================================
set -euo pipefail

NN_DIR=/opt/hadoop/data/nn
DN_DIR=/opt/hadoop/data/dn
mkdir -p "$NN_DIR" "$DN_DIR" /opt/hadoop/data/tmp

if [ ! -f "$NN_DIR/current/VERSION" ]; then
  echo "[init] 首次启动，格式化 NameNode ..."
  hdfs namenode -format -nonInteractive -force
else
  echo "[init] 检测到已有 NameNode 元数据，跳过格式化"
fi

echo "[init] 启动 NameNode / DataNode ..."
hdfs --daemon start namenode
hdfs --daemon start datanode

# 首次启动时 NN 会等 DataNode 上报块后才退出安全模式，最多等 2 分钟
for i in $(seq 1 60); do
  if hdfs dfsadmin -safemode get 2>/dev/null | grep -q "OFF"; then
    echo "[init] NameNode 已退出安全模式（第 ${i} 次探测）"
    break
  fi
  sleep 2
done

# 数仓目录（与 hive_ddl.hql 里的 LOCATION 一一对应）
hdfs dfs -mkdir -p \
  /seckill/ods/orders \
  /seckill/ods/order_item \
  /seckill/ods/user_behavior \
  /seckill/dwd \
  /seckill/dws \
  /seckill/ads \
  /user/hive/warehouse \
  /tmp/hive
hdfs dfs -chmod -R 777 /seckill /user/hive /tmp

echo "[init] HDFS 目录就绪："
hdfs dfs -ls /seckill

# 容器要保持运行：daemon 进程的日志会写到 /opt/hadoop/logs，这里不发散日志文件
# （文件名随用户/主机名变化，glob 可能为空导致 tail 直接退出），用 tail -f /dev/null 挂住
exec tail -f /dev/null
