# -*- coding: utf-8 -*-
"""
ML 特征导出（Spark）
====================
输入：DWS 表 dws_sku_sale_1d（SKU 日粒度：浏览/加购/支付/GMV/加购率）
输出：/seckill/ml/sku_features 下的 CSV（单文件），供 deploy/ml/train_hot.py 训练

特征构造思路（对齐设计文档 10.3）：
  - 当天：曝光(view)、加购(cart)、成交单数、GMV、加购率
  - 近 3 日滚动均值：衡量"热度斜率"，比单日值更抗抖动
  - 星期几：大促/周末效应
  - 标签：次日成交单数（回归目标），对应"预测下一个活动周期的热度"

提交：
  docker compose -f deploy/docker-compose.dw.yml run --rm spark \
      --master "local[2]" --driver-memory 1200m /jobs/ml_export.py
"""
import sys

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.window import Window

HDFS = "hdfs://fb-hdfs:9000"
DWS_SKU = f"{HDFS}/seckill/dws/sku_sale_1d"
OUT = f"{HDFS}/seckill/ml/sku_features"


def main():
    spark = (SparkSession.builder
             .appName("flashbuy-ml-export")
             .config("spark.sql.session.timeZone", "Asia/Shanghai")
             .config("spark.sql.shuffle.partitions", "16")
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")

    dws = spark.read.parquet(DWS_SKU).select(
        F.col("dt").cast("date").alias("dt"),
        F.col("sku_id"), F.col("category"),
        F.col("paid_orders"), F.col("gmv"),
        F.col("view_cnt"), F.col("cart_cnt"), F.col("ctr"),
    )

    # 同一 SKU 按天排序：用于滚动均值（过去 3 天）与次日标签
    w = Window.partitionBy("sku_id").orderBy("dt")
    w3 = w.rowsBetween(-2, 0)

    feat = (dws
            .withColumn("view_ma3", F.round(F.avg("view_cnt").over(w3), 4))
            .withColumn("cart_ma3", F.round(F.avg("cart_cnt").over(w3), 4))
            .withColumn("paid_ma3", F.round(F.avg("paid_orders").over(w3), 4))
            .withColumn("dow", F.dayofweek("dt"))
            # 标签：该 SKU 次日成交单数（最后一天自然为 null，训练时过滤）
            .withColumn("label_paid_next", F.lead("paid_orders", 1).over(w)))

    train = feat.filter(F.col("label_paid_next").isNotNull())

    (train.select(
        "sku_id", "category", "view_cnt", "cart_cnt", "paid_orders", "ctr", "gmv",
        "view_ma3", "cart_ma3", "paid_ma3", "dow", "label_paid_next", "dt")
     .repartition(1)
     .write.mode("overwrite")
     .option("header", "true")
     .csv(OUT))

    print(f"[ML] 特征导出完成：{train.count():,} 行 → {OUT}", flush=True)
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
