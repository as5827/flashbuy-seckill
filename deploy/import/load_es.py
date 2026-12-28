# -*- coding: utf-8 -*-
"""
Elasticsearch 商品索引导入（Bulk API）
=====================================
把 product.csv（20 万商品）索引进 ES，支撑 M2 多维检索。
步骤：创建索引（用 deploy/ddl/es_product_index.json 的 mapping）→ 分批 bulk。

用法：
  python load_es.py --data <generated目录> [--es http://localhost:9200] [--recreate]
"""
import argparse
import csv
import json
import os

import requests


def create_index(es, index, mapping_path, recreate):
    """按 mapping 文件建索引；--recreate 时先删旧索引。"""
    if recreate:
        requests.delete(f"{es}/{index}", timeout=30)
    with open(mapping_path, encoding="utf-8") as f:
        body = json.load(f)
    r = requests.put(f"{es}/{index}", json=body, timeout=30)
    if r.status_code == 400 and "resource_already_exists" in r.text:
        print(f"索引 {index} 已存在，跳过创建")
        return
    r.raise_for_status()
    print(f"索引 {index} 创建成功")


def bulk_import(es, index, csv_path, batch=1000):
    """逐批构造 NDJSON：一行 action（_id=sku_id，幂等覆盖）+ 一行文档。"""
    actions = []
    sent = 0
    with open(csv_path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            doc = {
                "sku_id": int(row["sku_id"]),
                "title": row["title"],
                "category": row["category"],
                "price": float(row["price"]),
                "weight_g": int(row["weight_g"]),
                "seller_id": row["seller_id"],
            }
            actions.append(json.dumps({"index": {"_index": index, "_id": doc["sku_id"]}}))
            actions.append(json.dumps(doc, ensure_ascii=False))
            if len(actions) >= batch * 2:
                sent += send(es, actions)
                actions.clear()
    if actions:
        sent += send(es, actions)
    return sent


def send(es, actions):
    """发送一批 bulk，返回成功条数；有错误立即抛出，避免静默漏数据。"""
    payload = "\n".join(actions) + "\n"
    r = requests.post(f"{es}/_bulk", data=payload.encode("utf-8"),
                      headers={"Content-Type": "application/x-ndjson"}, timeout=120)
    r.raise_for_status()
    resp = r.json()
    if resp.get("errors"):
        first = next(i for i in resp["items"] if "error" in i["index"])
        raise RuntimeError(f"bulk 存在失败：{first['index']['error']}")
    return len(actions) // 2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True)
    ap.add_argument("--es", default="http://localhost:9200")
    ap.add_argument("--index", default="product")
    ap.add_argument("--mapping", default=os.path.join(os.path.dirname(__file__),
                                                      "..", "ddl", "es_product_index.json"))
    ap.add_argument("--recreate", action="store_true")
    args = ap.parse_args()

    create_index(args.es, args.index, args.mapping, args.recreate)
    print("开始 bulk 导入 ...")
    n = bulk_import(args.es, args.index, os.path.join(args.data, "product.csv"))
    print(f"导入 {n:,} 条")
    cnt = requests.get(f"{args.es}/{args.index}/_count", timeout=30).json()["count"]
    print(f"索引内文档数：{cnt:,}")


if __name__ == "__main__":
    main()
