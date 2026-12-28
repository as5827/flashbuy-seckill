# -*- coding: utf-8 -*-
"""
HDFS / Hive ODS 导入
====================
把 generated/ 下的 CSV 推入 HDFS 并注册为 ODS 分区：
  - orders / order_item：全量快照式 ODS，统一挂到 dt='2025-12-31' 一个分区
  - user_behavior     ：按 event_time 拆成 28 个日分区，再逐分区上传（演示分区裁剪）

前置：
  1) 已执行 deploy/ddl/hive_ddl.hql（建库建表）
  2) 本机或容器可执行 hdfs / hive 命令
     在容器中执行时用 --hdfs-cmd "docker exec namenode hdfs" --hive-cmd "docker exec hiveserver2 hive"

用法：
  python load_hive.py --data <generated目录> [--only behavior] [--skip-split]
"""
import argparse
import os
import shlex
import subprocess
import sys

import pandas as pd

# ODS 表与 HDFS 路径的对应关系（与 hive_ddl.hql 中 LOCATION 一致）
STATIC_TABLES = {
    "ods_orders": ("orders.csv", "/seckill/ods/orders"),
    "ods_order_item": ("order_item.csv", "/seckill/ods/order_item"),
}
BEHAVIOR_TABLE = "ods_user_behavior"
BEHAVIOR_PATH = "/seckill/ods/user_behavior"
SNAPSHOT_DT = "2025-12-31"          # 订单 ODS 的全量快照分区


def run(cmd, **kw):
    """统一执行外部命令并检查退出码。"""
    print("  $ " + " ".join(cmd), flush=True)
    p = subprocess.run(cmd, **kw)
    if p.returncode != 0:
        sys.exit(f"命令失败：{' '.join(cmd)}")
    return p


def to_container_path(path, maps):
    """宿主机路径 → 容器内路径。

    hdfs 命令是 `docker exec fb-hdfs hdfs ...` 在容器里执行的，
    宿主机路径（C:\\...）在容器内不存在，必须映射成挂载点（/data、/parts）。
    """
    if not maps:
        return path
    abspath = os.path.abspath(path)
    for host, remote in maps:
        host_abs = os.path.abspath(host)
        if abspath.lower().startswith(host_abs.lower()):
            rel = os.path.relpath(abspath, host_abs).replace("\\", "/")
            return remote.rstrip("/") + ("/" + rel if rel != "." else "")
    sys.exit(f"路径 {path} 没有命中任何 --map 映射规则")


def put_partition(hdfs_cmd, table, local_file, hdfs_dir, dt, maps=None):
    """上传文件到 HDFS 分区目录，并在 Hive 中注册该分区。"""
    remote_dir = f"{hdfs_dir}/dt={dt}"
    run(hdfs_cmd + ["dfs", "-mkdir", "-p", remote_dir])
    run(hdfs_cmd + ["dfs", "-put", "-f", to_container_path(local_file, maps), remote_dir + "/"])


def add_partition(hive_cmd, table, hdfs_dir, dt):
    """ALTER TABLE ADD PARTITION，让 ODS 外部表识别新分区。"""
    sql = (f"ALTER TABLE seckill_dw.{table} ADD IF NOT EXISTS "
           f"PARTITION (dt='{dt}') LOCATION '{hdfs_dir}/dt={dt}';")
    run(hive_cmd + ["-e", sql])


def split_behavior_by_day(data_dir, work_dir):
    """把 user_behavior.csv 按 event_time 拆成 28 个日分区文件。

    行为日志跨 2025-11-01 ~ 2025-11-28，若不拆分直接整文件上传，
    后面"按 dt 分区裁剪"就无从谈起，所以这里必须按天落地。
    """
    os.makedirs(work_dir, exist_ok=True)
    src = os.path.join(data_dir, "user_behavior.csv")
    written = {}
    print("拆分行为日志为日分区文件 ...", flush=True)
    for chunk in pd.read_csv(src, chunksize=300000):
        # epoch 秒 → 日期字符串。生成端 BASE_TS 用本地时区（Asia/Shanghai），
        # 这里必须同样按本地时区取日期，否则分区会比业务日期偏移一天。
        days = (pd.to_datetime(chunk["event_time"], unit="s", utc=True)
                .dt.tz_convert("Asia/Shanghai").dt.strftime("%Y-%m-%d"))
        for dt, grp in chunk.groupby(days):
            path = os.path.join(work_dir, f"{dt}.csv")
            # 分区文件不带表头（ODS 表已定义列），追加写
            grp.to_csv(path, mode="a", header=not os.path.exists(path),
                       index=False, encoding="utf-8")
            written[dt] = written.get(dt, 0) + len(grp)
    print(f"  共拆出 {len(written)} 个分区")
    return sorted(written.keys())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--hdfs-cmd", default="hdfs")
    ap.add_argument("--hive-cmd", default="hive")
    ap.add_argument("--only", default="", choices=["", "orders", "behavior"])
    ap.add_argument("--skip-split", action="store_true", help="行为分区文件已存在时跳过拆分")
    ap.add_argument("--work-dir", default=os.path.join(os.path.dirname(__file__), "_behavior_parts"))
    # 形如 --map "C:/x/generated=/data" --map "C:/.../_behavior_parts=/parts"
    ap.add_argument("--map", action="append", default=[],
                    help="宿主机目录=容器挂载点，hdfs 命令在容器内执行时必需")
    args = ap.parse_args()

    hdfs_cmd = shlex.split(args.hdfs_cmd)
    hive_cmd = shlex.split(args.hive_cmd)
    maps = []
    for item in args.map:
        if "=" not in item:
            sys.exit(f"--map 格式应为 宿主机目录=容器路径，收到：{item}")
        host, remote = item.split("=", 1)
        maps.append((host, remote))

    # 1) 订单 / 明细：全量快照分区
    if args.only in ("", "orders"):
        for table, (filename, hdfs_dir) in STATIC_TABLES.items():
            path = os.path.join(args.data, filename)
            print(f"[{table}] 上传 {filename} → dt={SNAPSHOT_DT}", flush=True)
            put_partition(hdfs_cmd, table, path, hdfs_dir, SNAPSHOT_DT, maps)
            add_partition(hive_cmd, table, hdfs_dir, SNAPSHOT_DT)

    # 2) 行为日志：日分区
    if args.only in ("", "behavior"):
        days = split_behavior_by_day(args.data, args.work_dir) if not args.skip_split \
            else sorted(f[:-4] for f in os.listdir(args.work_dir) if f.endswith(".csv"))
        for dt in days:
            path = os.path.join(args.work_dir, f"{dt}.csv")
            print(f"[{BEHAVIOR_TABLE}] 分区 dt={dt}", flush=True)
            put_partition(hdfs_cmd, BEHAVIOR_TABLE, path, BEHAVIOR_PATH, dt, maps)
        # 28 个分区逐个 ALTER 每次都要起一个 Hive JVM，太慢；
        # 改用 MSCK REPAIR TABLE 一次扫目录自动注册（等价且快一个数量级）
        run(hive_cmd + ["-e", f"MSCK REPAIR TABLE seckill_dw.{BEHAVIOR_TABLE};"])

    print("ODS 导入完成。校验：hive -e \"SHOW PARTITIONS seckill_dw.ods_user_behavior\"")
    print("下一步：用 Spark 作业把 ODS 清洗成 DWD（Parquet），再聚合 DWS/ADS。")


if __name__ == "__main__":
    main()
