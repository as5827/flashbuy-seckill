# -*- coding: utf-8 -*-
"""
Spark 批量 ETL：ODS → DWD → DWS → ADS
=====================================
提交方式（容器内，local 模式，不开 YARN）：
  docker compose -f deploy/docker-compose.dw.yml run --rm spark \
      --master "local[2]" --driver-memory 1200m \
      --jars /jars/mysql-connector-j-8.3.0.jar \
      /jobs/etl_dw.py

分层职责：
  ODS  ：HDFS 上的原始 CSV（由 deploy/import/load_hive.py 上传）
  DWD  ：清洗 + 宽表，Parquet + Snappy，按 dt 分区（分区裁剪的前提）
  DWS  ：SKU 日粒度轻度汇总（ML 特征来源）
  ADS  ：GMV 日报 / 转化漏斗 / 类目榜单，回写 MySQL 供前端直查

为什么 DWD 用 Parquet 而不是继续留 CSV：
  1) 列存 + Snappy：漏斗类查询只扫 event_type 一列，IO 降一个量级；
  2) 分区裁剪：WHERE dt='2025-11-20' 只读一个目录，而不是 28 天全表。
"""
import sys

from pyspark.sql import SparkSession, functions as F
from pyspark.sql.types import (
    DecimalType, IntegerType, LongType, StringType, TimestampType,
)

HDFS = "hdfs://fb-hdfs:9000"
ODS_ORDERS = f"{HDFS}/seckill/ods/orders/dt=2025-12-31"
ODS_ITEMS = f"{HDFS}/seckill/ods/order_item/dt=2025-12-31"
ODS_BEHAVIOR = f"{HDFS}/seckill/ods/user_behavior"
DWD_DETAIL = f"{HDFS}/seckill/dwd/order_detail"
DWD_BEHAVIOR = f"{HDFS}/seckill/dwd/user_behavior"
DWS_SKU = f"{HDFS}/seckill/dws/sku_sale_1d"
ADS_GMV = f"{HDFS}/seckill/ads/gmv_report"
ADS_FUNNEL = f"{HDFS}/seckill/ads/funnel"
ADS_RANK = f"{HDFS}/seckill/ads/category_rank"

MYSQL_URL = ("jdbc:mysql://fb-mysql-master:3306/seckill"
             "?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai"
             "&rewriteBatchedStatements=true")
MYSQL_PROPS = {
    "user": "root",
    "password": "flashbuy123",
    "driver": "com.mysql.cj.jdbc.Driver",
}


def build_spark():
    """local[2] + 小 shuffle 分区：单机 8G 内存里既跑得动又不产生一堆小文件。"""
    spark = (SparkSession.builder
             .appName("flashbuy-dw-etl")
             .config("spark.sql.session.timeZone", "Asia/Shanghai")
             .config("spark.sql.shuffle.partitions", "8")
             .config("spark.sql.files.maxPartitionBytes", "134217728")
             .config("spark.hadoop.fs.defaultFS", HDFS)
             .getOrCreate())
    spark.sparkContext.setLogLevel("WARN")
    return spark


def read_ods_csv(spark, path):
    """ODS CSV 全部按字符串读进来，脏数据校验在类型转换阶段做。

    先 inferSchema 会为了猜类型全表扫一遍，且遇到脏值直接把整列判成 string，
    这里统一 string → 显式 cast，异常值 cast 成 null 后由后续过滤兜住。
    """
    return (spark.read
            .option("header", "true")
            .option("multiLine", "false")
            .option("mode", "PERMISSIVE")
            .csv(path))


def build_dwd(spark):
    """ODS 订单 + 明细 → DWD 订单明细宽表（按订单日期分区）。"""
    orders = (read_ods_csv(spark, ODS_ORDERS)
              .select(
                  F.col("order_no").cast(LongType()).alias("order_no"),
                  F.col("user_id").cast(LongType()).alias("user_id"),
                  F.col("activity_id").cast(LongType()).alias("activity_id"),
                  F.col("amount").cast(DecimalType(12, 2)).alias("amount"),
                  F.col("status").cast(IntegerType()).alias("status"),
                  F.col("payment_type").cast(StringType()).alias("payment_type"),
                  F.col("create_time").cast(TimestampType()).alias("create_time"),
              )
              # 主键为空/时间解析失败的脏行直接丢，否则分区字段 dt 会是 null
              .filter(F.col("order_no").isNotNull() & F.col("create_time").isNotNull()))

    items = (read_ods_csv(spark, ODS_ITEMS)
             .select(
                 F.col("order_no").cast(LongType()).alias("order_no"),
                 F.col("sku_id").cast(LongType()).alias("sku_id"),
                 F.col("category").cast(StringType()).alias("category"),
                 F.col("price").cast(DecimalType(10, 2)).alias("price"),
                 F.col("quantity").cast(IntegerType()).alias("quantity"),
                 F.col("freight_value").cast(DecimalType(10, 2)).alias("freight_value"),
             )
             .filter(F.col("order_no").isNotNull() & F.col("sku_id").isNotNull()))

    detail = (items.join(orders, "order_no", "inner")
              .select(
                  "order_no", "user_id", "activity_id", "sku_id", "category",
                  "price", "quantity", "freight_value", "amount", "status",
                  "payment_type", "create_time",
                  # 秒杀单的判定标准来自业务契约：activity_id>0 即秒杀场次
                  F.when(F.col("activity_id") > 0, F.lit(1)).otherwise(F.lit(0))
                   .cast(IntegerType()).alias("is_seckill"),
              )
              .withColumn("dt", F.date_format("create_time", "yyyy-MM-dd")))

    # 分区数 = 订单跨度天数（28 天），repartition 保证每分区一个文件而不是几十个小文件
    (detail.repartition("dt")
     .write.mode("overwrite")
     .partitionBy("dt")
     .option("compression", "snappy")
     .parquet(DWD_DETAIL))

    n = spark.read.parquet(DWD_DETAIL).count()
    print(f"[DWD] order_detail 写入 {n:,} 行", flush=True)
    return detail.cache()


def build_dwd_behavior(spark):
    """用户行为日志：epoch 秒 → 事件时间 → 按天分区。"""
    behavior = (read_ods_csv(spark, ODS_BEHAVIOR)
                .select(
                    F.col("event_id").cast(LongType()).alias("event_id"),
                    F.col("user_id").cast(LongType()).alias("user_id"),
                    F.col("sku_id").cast(LongType()).alias("sku_id"),
                    F.col("event_type").cast(StringType()).alias("event_type"),
                    F.col("session_id").cast(LongType()).alias("session_id"),
                    F.from_unixtime(F.col("event_time").cast(LongType()))
                     .cast(TimestampType()).alias("event_ts"),
                )
                .filter(F.col("event_ts").isNotNull() & F.col("user_id").isNotNull())
                .withColumn("dt", F.date_format("event_ts", "yyyy-MM-dd")))

    (behavior.repartition("dt")
     .write.mode("overwrite")
     .partitionBy("dt")
     .option("compression", "snappy")
     .parquet(DWD_BEHAVIOR))

    n = spark.read.parquet(DWD_BEHAVIOR).count()
    print(f"[DWD] user_behavior 写入 {n:,} 行", flush=True)
    return behavior.cache()


def build_dws(spark, detail, behavior):
    """DWS：SKU 日粒度汇总，ML 热度预测的特征表。"""
    sales = (detail.filter(F.col("status") == 1)   # 1=已支付
             .groupBy("dt", "sku_id", "category")
             .agg(F.countDistinct("order_no").alias("paid_orders"),
                  F.sum(F.col("price") * F.col("quantity")).cast(DecimalType(16, 2)).alias("gmv")))

    views = (behavior.groupBy("dt", "sku_id")
             .agg(F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("view_cnt"),
                  F.sum(F.when(F.col("event_type") == "cart", 1).otherwise(0)).alias("cart_cnt")))

    dws = (sales.join(views, ["dt", "sku_id"], "full_outer")
           .withColumn("paid_orders", F.coalesce("paid_orders", F.lit(0)))
           .withColumn("gmv", F.coalesce(F.col("gmv"), F.lit(0).cast(DecimalType(16, 2))))
           .withColumn("view_cnt", F.coalesce("view_cnt", F.lit(0)))
           .withColumn("cart_cnt", F.coalesce("cart_cnt", F.lit(0)))
           .withColumn("category", F.coalesce("category", F.lit("unknown")))
           # 加购率：分母加 1 保护，避免 0 浏览的 SKU 产生 null/NaN
           .withColumn("ctr", F.round(F.col("cart_cnt") / (F.col("view_cnt") + F.lit(1)), 6)))

    (dws.repartition("dt").write.mode("overwrite")
     .partitionBy("dt").option("compression", "snappy").parquet(DWS_SKU))
    print(f"[DWS] sku_sale_1d 写入 {dws.count():,} 行", flush=True)
    return dws


def rm_hdfs(spark, path):
    """删除 HDFS 目录（幂等重跑的前提）。

    overwrite 只会覆盖同名文件，历史分区残留会让 ADS 报表出现"昨天的旧行"，
    所以每次写之前先整目录清掉。Hive 表是 EXTERNAL + LOCATION，删目录不影响元数据。
    """
    jvm = spark._jvm
    hpath = jvm.org.apache.hadoop.fs.Path(path)
    fs = hpath.getFileSystem(spark._jsc.hadoopConfiguration())
    if fs.exists(hpath):
        fs.delete(hpath, True)


def build_ads(spark, detail, behavior):
    """ADS：三张报表，落地 HDFS 后同步回写 MySQL。

    三张表都按 dt 目录分区：一是和 hive_ddl.hql 的 PARTITIONED BY (dt) 对齐，
    二是 MSCK REPAIR TABLE 才能从目录名识别出分区。
    """
    paid = detail.filter(F.col("status") == 1)

    rm_hdfs(spark, ADS_GMV)
    gmv = (paid.groupBy("dt")
           .agg(F.sum(F.col("price") * F.col("quantity")).cast(DecimalType(16, 2)).alias("gmv"),
                F.countDistinct("order_no").cast(IntegerType()).alias("paid_orders")))
    (gmv.repartition(1).write.mode("overwrite").partitionBy("dt")
     .option("compression", "snappy").parquet(ADS_GMV))

    rm_hdfs(spark, ADS_FUNNEL)
    funnel = (behavior.groupBy("dt")
              .agg(F.sum(F.when(F.col("event_type") == "view", 1).otherwise(0)).alias("view_cnt"),
                   F.sum(F.when(F.col("event_type") == "cart", 1).otherwise(0)).alias("cart_cnt"),
                   F.sum(F.when(F.col("event_type") == "purchase", 1).otherwise(0)).alias("purchase_cnt"))
              .withColumn("view2cart", F.round(F.col("cart_cnt") / (F.col("view_cnt") + F.lit(1)), 6))
              .withColumn("cart2buy", F.round(F.col("purchase_cnt") / (F.col("cart_cnt") + F.lit(1)), 6)))
    (funnel.repartition(1).write.mode("overwrite").partitionBy("dt")
     .option("compression", "snappy").parquet(ADS_FUNNEL))

    rm_hdfs(spark, ADS_RANK)

    from pyspark.sql.window import Window
    rank = (paid.groupBy("dt", "category")
            .agg(F.sum(F.col("price") * F.col("quantity")).cast(DecimalType(16, 2)).alias("gmv"),
                 F.countDistinct("order_no").cast(IntegerType()).alias("paid_orders"))
            .withColumn("rk", F.row_number().over(
                Window.partitionBy("dt").orderBy(F.col("gmv").desc()))))
    (rank.repartition("dt").write.mode("overwrite").partitionBy("dt")
     .option("compression", "snappy").parquet(ADS_RANK))

    print(f"[ADS] gmv={gmv.count()} funnel={funnel.count()} rank={rank.count()} 行", flush=True)
    return gmv, funnel, rank


def write_mysql(df, table, cols):
    """ADS 回写 MySQL：先 TRUNCATE 再写，保证幂等（重跑不会翻倍）。"""
    out = df.select(*cols).withColumn("dt", F.to_date("dt"))
    # 注意：Spark 3.5 的 jdbc(url, table, mode, properties) 第 3 个位置参数是 mode，
    # 连接信息必须用关键字 properties= 传，否则会被当成 mode 传给 JVM（报 HashMap 错误）
    (out.write.mode("overwrite")
     .option("truncate", "true")
     .option("batchsize", 500)
     .jdbc(MYSQL_URL, table, properties=MYSQL_PROPS))
    print(f"[ADS→MySQL] {table} 写入 {out.count()} 行", flush=True)


def main():
    spark = build_spark()
    print(f"Spark {spark.version} 启动，开始 ETL ...", flush=True)

    detail = build_dwd(spark)
    behavior = build_dwd_behavior(spark)
    build_dws(spark, detail, behavior)
    gmv, funnel, rank = build_ads(spark, detail, behavior)

    write_mysql(gmv, "ads_gmv_report", ["dt", "gmv", "paid_orders"])
    write_mysql(funnel, "ads_funnel",
                ["dt", "view_cnt", "cart_cnt", "purchase_cnt", "view2cart", "cart2buy"])
    write_mysql(rank, "ads_category_rank", ["dt", "category", "gmv", "paid_orders", "rk"])

    print("ETL 全部完成。", flush=True)
    spark.stop()
    return 0


if __name__ == "__main__":
    sys.exit(main())
