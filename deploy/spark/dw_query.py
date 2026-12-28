# -*- coding: utf-8 -*-
"""
数仓查询层（Spark SQL）
=======================
Hive 侧负责 DDL 与元数据（deploy/ddl/hive_ddl.hql），查询执行交给 Spark SQL：
单机 16G 内存下不再额外起 YARN / HiveServer2，Spark 直接读同一份 HDFS 目录，
表结构与分区规则完全沿用 Hive 定义（Hive-on-Spark 形态）。

提交：
  docker compose -f deploy/docker-compose.dw.yml run --rm spark \
      --master "local[2]" --driver-memory 1200m /jobs/dw_query.py
"""
import sys

from pyspark.sql import SparkSession, functions as F

HDFS = "hdfs://fb-hdfs:9000"
DWD_DETAIL = f"{HDFS}/seckill/dwd/order_detail"
DWD_BEHAVIOR = f"{HDFS}/seckill/dwd/user_behavior"
DWS_SKU = f"{HDFS}/seckill/dws/sku_sale_1d"


def main():
    spark = (SparkSession.builder
             .appName("flashbuy-dw-query")
             .config("spark.sql.session.timeZone", "Asia/Shanghai")
             .config("spark.sql.shuffle.partitions", "8")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    detail = spark.read.parquet(DWD_DETAIL)
    behavior = spark.read.parquet(DWD_BEHAVIOR)
    dws = spark.read.parquet(DWS_SKU)
    detail.createOrReplaceTempView("dwd_order_detail")
    behavior.createOrReplaceTempView("dwd_user_behavior")
    dws.createOrReplaceTempView("dws_sku_sale_1d")

    print("=" * 72)
    print("1) 分区裁剪：带 dt 条件 vs 全表，看执行计划里的 PartitionFilters / 文件数")
    print("=" * 72)
    spark.sql("""EXPLAIN SELECT category, SUM(price*quantity) AS gmv
                 FROM dwd_order_detail WHERE dt='2025-11-20' GROUP BY category""") \
         .select("plan").show(30, truncate=False)

    print("=" * 72)
    print("2) 单日 GMV / 支付单数（DWD 直接聚合）")
    print("=" * 72)
    spark.sql("""SELECT dt, ROUND(SUM(price*quantity), 2) AS gmv, COUNT(DISTINCT order_no) AS paid_orders
                 FROM dwd_order_detail WHERE dt='2025-11-20' AND status=1 GROUP BY dt""") \
         .show(truncate=False)

    print("=" * 72)
    print("3) 转化漏斗（DWD 行为表）")
    print("=" * 72)
    spark.sql("""SELECT dt,
                        SUM(IF(event_type='view',1,0))     AS view_cnt,
                        SUM(IF(event_type='cart',1,0))     AS cart_cnt,
                        SUM(IF(event_type='purchase',1,0)) AS purchase_cnt,
                        ROUND(SUM(IF(event_type='cart',1,0)) / (SUM(IF(event_type='view',1,0)) + 1), 4) AS view2cart
                 FROM dwd_user_behavior WHERE dt='2025-11-20' GROUP BY dt""") \
         .show(truncate=False)

    print("=" * 72)
    print("4) 类目销售额 Top5（DWD 宽表，按 dt 裁剪）")
    print("=" * 72)
    spark.sql("""SELECT category, ROUND(SUM(price*quantity), 2) AS gmv, COUNT(DISTINCT order_no) AS paid_orders
                 FROM dwd_order_detail WHERE dt='2025-11-20' AND status=1
                 GROUP BY category ORDER BY gmv DESC LIMIT 5""") \
         .show(truncate=False)

    print("=" * 72)
    print("5) DWS 特征样例：ML 热度预测的输入（浏览/加购/成交/加购率）")
    print("=" * 72)
    spark.sql("""SELECT sku_id, category, paid_orders, gmv, view_cnt, cart_cnt, ctr
                 FROM dws_sku_sale_1d WHERE dt='2025-11-20'
                 ORDER BY view_cnt DESC LIMIT 5""") \
         .show(truncate=False)

    print("=" * 72)
    print("6) 分区盘点：DWD/DWS 分层数据量与分区数")
    print("=" * 72)
    spark.sql("""SELECT 'dwd_order_detail' AS layer, COUNT(*) AS rows, COUNT(DISTINCT dt) AS parts
                 FROM dwd_order_detail
                 UNION ALL
                 SELECT 'dwd_user_behavior', COUNT(*), COUNT(DISTINCT dt) FROM dwd_user_behavior
                 UNION ALL
                 SELECT 'dws_sku_sale_1d', COUNT(*), COUNT(DISTINCT dt) FROM dws_sku_sale_1d""") \
         .show(truncate=False)

    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
