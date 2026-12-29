# -*- coding: utf-8 -*-
"""
秒杀接口压测（E1 梯度 / E2 均匀-倾斜对比）
=========================================
只依赖标准库，用 http.client 保持长连接，多线程施压。

两种请求分布：
  uniform —— 20 个在售 SKU 平均分摊，模拟"没有运营主推"的自然流量
  hot     —— 80% 流量打同一个 SKU（10728），其余均摊，模拟"主推爆款"

用法：
  python load_test.py --dist uniform --total 2000 --workers 32
  python load_test.py --dist hot     --total 2000 --workers 32

产出：
  docs/bench/{dist}_{workers}.json   汇总（TPS / P50 / P95 / P99 / 错误率 / 售罄率）
  docs/bench/{dist}_{workers}.csv    每次请求的原始记录（时间戳、耗时、业务码）
"""
import argparse
import csv
import json
import os
import random
import statistics
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection

# 活动 1 的在售 SKU（与 seckill_item 一致）
SKUS = [10728, 16243, 20177, 28556, 44145, 45039, 54667, 70353, 71505, 78314,
        82408, 83443, 107562, 120874, 130372, 136178, 147461, 161260, 166416, 195468]
HOT_SKU = 10728

HOST = "localhost"
PORT = 8088
PATH = "/api/seckill/order"

lock = threading.Lock()
records = []          # (epoch_ms, latency_ms, code, msg)


def pick_sku(dist):
    """按分布选 SKU：hot 让 80% 流量砸向同一个热点商品。"""
    if dist == "hot" and random.random() < 0.8:
        return HOT_SKU
    return random.choice(SKUS if dist == "uniform" else SKUS[1:])


def worker(args):
    """一个线程跑 n 次请求，复用同一条 TCP 连接。"""
    total, dist, base_uid, conn_holder = args
    conn = None
    local = []
    for i in range(total):
        if conn is None:
            conn = HTTPConnection(HOST, PORT, timeout=10)
        uid = base_uid + i
        body = json.dumps({
            "requestId": str(uuid.uuid4()),
            "userId": uid,
            "activityId": 1,
            "skuId": pick_sku(dist),
        }).encode()
        t0 = time.perf_counter()
        try:
            conn.request("POST", PATH, body,
                         {"Content-Type": "application/json", "Connection": "keep-alive"})
            resp = conn.getresponse()
            data = resp.read()
            latency = (time.perf_counter() - t0) * 1000
            try:
                j = json.loads(data.decode())
                code, msg = j.get("code"), j.get("msg")
            except Exception:
                code, msg = -1, "非 JSON 响应"
        except Exception as e:
            latency = (time.perf_counter() - t0) * 1000
            code, msg = -2, type(e).__name__
            try:
                conn.close()
            except Exception:
                pass
            conn = None
        local.append((int(time.time() * 1000), round(latency, 2), code, msg))
    if conn:
        conn.close()
    with lock:
        records.extend(local)


def pct(sorted_vals, p):
    """最近秩法取分位，样本少时也不做插值猜测。"""
    if not sorted_vals:
        return 0.0
    k = max(0, min(len(sorted_vals) - 1, int(round(p / 100 * len(sorted_vals) + 0.5)) - 1))
    return sorted_vals[k]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default="uniform", choices=["uniform", "hot"])
    ap.add_argument("--total", type=int, default=2000)
    ap.add_argument("--workers", type=int, default=32)
    ap.add_argument("--tag", default="")
    args = ap.parse_args()

    per = args.total // args.workers
    tasks = []
    for w in range(args.workers):
        # 每个线程用互不重叠的会员号段，避免"限购一件"干扰延迟统计
        tasks.append((per, args.dist, 900000 + w * 100000, None))

    print(f"开始压测 dist={args.dist} total={per * args.workers} workers={args.workers}", flush=True)
    t0 = time.perf_counter()
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(worker, tasks))
    wall = time.perf_counter() - t0

    lat = sorted(r[1] for r in records)
    ok = sum(1 for r in records if r[2] == 0)
    soldout = sum(1 for r in records if r[2] == 1001)
    err = sum(1 for r in records if r[2] not in (0, 1001, 1002, 1003))

    summary = {
        "dist": args.dist,
        "workers": args.workers,
        "total": len(records),
        "wallSeconds": round(wall, 2),
        "tps": round(len(records) / wall, 1),
        "p50": round(pct(lat, 50), 2),
        "p90": round(pct(lat, 90), 2),
        "p95": round(pct(lat, 95), 2),
        "p99": round(pct(lat, 99), 2),
        "max": round(lat[-1], 2) if lat else 0,
        "avg": round(statistics.fmean(lat), 2) if lat else 0,
        "success": ok,
        "successRate": round(ok / len(records) * 100, 2),
        "soldout": soldout,
        "soldoutRate": round(soldout / len(records) * 100, 2),
        "error": err,
    }

    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = os.path.abspath(os.path.join(here, "..", "..", "docs", "bench"))
    os.makedirs(out_dir, exist_ok=True)
    stem = f"{args.dist}_{args.workers}{('_' + args.tag) if args.tag else ''}"
    with open(os.path.join(out_dir, stem + ".json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)
    with open(os.path.join(out_dir, stem + ".csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["epoch_ms", "latency_ms", "code", "msg"])
        w.writerows(records)

    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
