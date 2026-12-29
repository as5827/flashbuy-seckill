# -*- coding: utf-8 -*-
"""
生成「闪电购」数据库架构图（SVG + HTML 包装），再用 Edge 无头截图导出 PNG。
用法：python deploy/ppt/db_diagram.py
输出：docs/img/db-architecture.svg / .html，PNG 由 Edge 截图生成
"""
import os

W, H = 1680, 1180
CN = "Microsoft YaHei, PingFang SC, sans-serif"
MONO = "Cascadia Mono, Consolas, monospace"

out = []


def add(s):
    out.append(s)


def box(x, y, w, h, fill="#FFFFFF", stroke="#E2E8F4", r=10, sw=1.2, dash=None):
    d = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{r}" fill="{fill}" '
        f'stroke="{stroke}" stroke-width="{sw}"{d}/>')


def txt(x, y, s, size=13, color="#0D1B3E", weight="400", family=CN, anchor="start", opacity=1):
    s = (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
    add(f'<text x="{x}" y="{y}" font-family="{family}" font-size="{size}" fill="{color}" '
        f'font-weight="{weight}" text-anchor="{anchor}" opacity="{opacity}">{s}</text>')


def store(x, y, w, h, name, tech, color, lines, mono_from=0, header=44):
    """通用存储卡片：彩色标题条 + 等宽字体的表/键清单。"""
    box(x, y, w, h)
    add(f'<path d="M{x} {y+14} a14 14 0 0 1 14 -14 h{w-28} a14 14 0 0 1 14 14 v{header-14} h-{w} z" fill="{color}"/>')
    txt(x + 16, y + 29, name, 15, "#FFFFFF", "700")
    txt(x + 16 + len(name) * 15 + 14, y + 29, tech, 11.5, "#FFFFFF", "400", CN, opacity=0.85)
    cy = y + header + 22
    for i, ln in enumerate(lines):
        fam = MONO if i >= mono_from else CN
        size = 12 if fam == MONO else 12.5
        col = "#33415C" if fam == MONO else "#0D1B3E"
        txt(x + 16, cy, ln, size, col, "400", fam)
        cy += 21


def arrow(pts, color="#7B8FB8", label=None, lx=0, ly=0, lcolor=None, dash=None, width=1.6):
    d = "M " + " L ".join(f"{p[0]} {p[1]}" for p in pts)
    dd = f' stroke-dasharray="{dash}"' if dash else ""
    add(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{width}"{dd} '
        f'marker-end="url(#arrow)" stroke-linejoin="round"/>')
    if label:
        txt(lx, ly, label, 11.5, lcolor or color, "600", CN)


# ---------------- 画布 ----------------
add(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
add('<defs><marker id="arrow" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" '
    'orient="auto-start-reverse"><path d="M 0 0 L 10 5 L 0 10 z" fill="#7B8FB8"/></marker></defs>')
add(f'<rect width="{W}" height="{H}" fill="#F7F9FD"/>')
add(f'<rect x="0" y="0" width="{W}" height="6" fill="#1654FF"/>')

txt(60, 62, "闪电购 FlashBuy · 数据库架构图", 30, "#0D1B3E", "700")
txt(60, 96, "六种存储在同一条秒杀链路上的分工与数据流向　|　MySQL 636 万行 · Mongo 92.7 万条 · ES 20 万条 · Hive DWD 373 万行",
    12.5, "#6B7A99")

# ---------------- 存储卡片 ----------------
REDIS_C = "#C6302B"
KAFKA_C = "#1B2A4A"
MYSQL_C = "#0B63C5"
MONGO_C = "#0B8F62"
ES_C = "#C77A0A"
HIVE_C = "#6D4AD8"

store(80, 470, 400, 250, "Redis 7.2", "库存与缓存 · 单节点", REDIS_C, [
    "seckill:stock:{act}:{sku}      String  剩余库存",
    "seckill:user:{act}:{sku}:{uid} String  限购标记 TTL 24h",
    "product:cache:{md5}            String  检索结果缓存",
    "ml:hot:sku                     ZSet    预测热度榜 Top20",
    "ml:pred:{sku}                  String  次日预测单量",
    "策略：noeviction，库存 key 绝不被淘汰",
], mono_from=0)

store(590, 150, 320, 210, "Kafka 3.7", "削峰 · KRaft 单节点", KAFKA_C, [
    "topic  seckill-order",
    "partitions  12    rf  1",
    "group  seckill-order-consumer",
    "acks=all  幂等生产者  batch 50",
    "手动提交位点，支持重放补数",
], mono_from=0)

# MySQL 双栏
box(1010, 400, 430, 330)
add(f'<path d="M1010 414 a14 14 0 0 1 14 -14 h402 a14 14 0 0 1 14 14 v30 h-430 z" fill="{MYSQL_C}"/>')
txt(1026, 429, "MySQL 8.0", 15, "#FFFFFF", "700")
txt(1126, 429, "权威事实 · 主从 (GTID)", 11.5, "#FFFFFF", opacity=0.85)
left = ["product     PK sku_id", "customer    PK user_id", "activity    PK id", "seckill_item PK(act,sku)",
        "orders      PK order_no", "  idx (user_id, create_time)"]
right = ["order_item   PK(order_no,seq)", "order_idempotent uk_req", "rt_gmv_1m    实时 GMV", 
         "rt_sku_hot_5m 热榜", "ads_gmv_report 报表", "reconcile_diff 对账差异"]
cy = 400 + 44 + 22
for i in range(6):
    txt(1026, cy + i * 21, left[i], 11.5, "#33415C", "400", MONO)
    txt(1236, cy + i * 21, right[i], 11.5, "#33415C", "400", MONO)
txt(1026, 400 + 44 + 22 + 6 * 21 + 14, "636 万行 · 唯一键兜底幂等 · 主从 GTID 复制", 11.5, "#6B7A99")

store(620, 770, 380, 250, "MongoDB 7", "订单快照 · 分片集群", MONGO_C, [
    "mongos :27027 → config×1 + shard×2",
    "db.seckill.order_snapshot",
    "  {order_no, userId, items[], amount…}",
    "  idx order_no（唯一）",
    "snap_hashed  hashed(_id)  均匀 49.8/50.2",
    "snap_range   {order_no:1} 倾斜 100%→sh1",
], mono_from=1)

store(1010, 110, 430, 210, "Elasticsearch 8.13", "商品检索 · 单节点", ES_C, [
    "index  product    200,000 docs",
    "title    text  catalog_analyzer",
    "         (pattern_replace 下划线→空格)",
    "category keyword     price double",
    "查询：multi_match + term + range",
], mono_from=1)

# Hive 分层卡片
box(1080, 770, 520, 300)
add(f'<path d="M1080 784 a14 14 0 0 1 14 -14 h492 a14 14 0 0 1 14 14 v30 h-520 z" fill="{HIVE_C}"/>')
txt(1096, 799, "HDFS + Hive 3.1", 15, "#FFFFFF", "700")
txt(1232, 799, "离线数仓 · 四层分区表", 11.5, "#FFFFFF", opacity=0.85)
layers = [
    ("ODS", "ods_orders / ods_order_item / ods_user_behavior", "TEXT · dt 分区 · 可重放", "#1654FF"),
    ("DWD", "dwd_order_detail / dwd_user_behavior", "PARQUET+Snappy · 373 万行/362 分区", "#0E8CD8"),
    ("DWS", "dws_sku_sale_1d", "SKU 日汇总 · 180 万行", "#0B8F62"),
    ("ADS", "ads_gmv_report / ads_funnel / ads_category_rank", "报表 · 回写 MySQL", "#E8590C"),
]
cy = 770 + 44 + 8
for tag, tables, note, c in layers:
    add(f'<rect x="1096" y="{cy}" width="36" height="34" rx="6" fill="{c}" opacity="0.14"/>')
    txt(1104, cy + 22, tag, 11, c, "700", MONO)
    txt(1142, cy + 15, tables, 11, "#33415C", "400", MONO)
    txt(1142, cy + 31, note, 10, "#6B7A99")
    cy += 62

# 计算引擎
engines = [
    ("Flink 1.18", "实时：Kafka → 1min GMV / 5min 热榜", "结果写 rt_gmv_1m、rt_sku_hot_5m", "#E8590C"),
    ("Spark 3.5", "离线：ODS → DWD → DWS → ADS", "local[2]，与 Hive 共用 LOCATION", "#D6336C"),
    ("LightGBM 4.7", "预测：DWS 特征 → 次日热度 Top20", "命中率 87.9%，写 Redis 预热", "#0EA5A0"),
]
cy = 785
for name, l1, l2, c in engines:
    box(80, cy, 480, 84)
    add(f'<rect x="80" y="{cy}" width="5" height="84" rx="2" fill="{c}"/>')
    txt(102, cy + 26, name, 13.5, "#0D1B3E", "700")
    txt(215, cy + 26, l1, 11, "#6B7A99")
    txt(102, cy + 52, l2, 11, "#0D1B3E", "400", MONO)
    cy += 96

# ---------------- 服务中枢 ----------------
box(590, 490, 300, 180, fill="#0D1B3E", stroke="#0D1B3E")
txt(614, 524, "Spring Boot 服务层", 15, "#FFFFFF", "700")
txt(614, 545, "端口 8088 · Spring Boot 3.2", 11, "#8FA6D8")
svc = ["/api/seckill/order   秒杀下单", "/api/order/{no}       订单详情",
       "/api/product/search   检索", "/api/dashboard/*      运营大屏", "/api/admin/reconcile  对账补偿"]
for i, s in enumerate(svc):
    txt(614, 573 + i * 20, s, 11, "#D9E2F2", "400", MONO)

# ---------------- 数据流 ----------------
arrow([(590, 580), (480, 580)], "#C6302B")
txt(492, 566, "① Lua 扣减 / 读缓存", 11, "#C6302B", "600")

arrow([(740, 490), (740, 360)], "#1B2A4A")
txt(750, 420, "② 扣减成功发消息", 11, "#1B2A4A", "600")

arrow([(910, 255), (965, 255), (965, 430), (1010, 430)], "#0B63C5")
add('<g transform="rotate(-90 992 345)">'
    f'<text x="992" y="345" font-family="{CN}" font-size="11" fill="#0B63C5" '
    'font-weight="600" text-anchor="middle">③ 消费端批量幂等落库</text></g>')

arrow([(740, 770), (740, 670)], "#0B8F62", width=1.6, dash="6 4")
txt(752, 712, "④ 快照读写", 11, "#0B8F62", "600")

arrow([(890, 560), (1010, 560)], "#0B63C5")
txt(896, 546, "⑤ 事实与结果查询", 11, "#0B63C5", "600")

arrow([(890, 500), (975, 500), (975, 300), (1010, 300)], "#C77A0A")
txt(986, 372, "⑥ 检索", 11, "#C77A0A", "600")

arrow([(590, 300), (560, 300), (560, 826)], "#E8590C", dash="6 4")
add('<g transform="rotate(-90 516 690)">'
    f'<text x="516" y="690" font-family="{CN}" font-size="11" fill="#E8590C" '
    'font-weight="600" text-anchor="middle">⑦ 实时消费</text></g>')

arrow([(520, 785), (520, 742), (1160, 742), (1160, 730)], "#E8590C")
txt(862, 700, "⑧ 窗口结果写 rt_* 表", 11, "#E8590C", "600")

arrow([(1330, 770), (1330, 730)], "#D6336C")
txt(1342, 748, "⑨ T+1 ETL / ADS 回写", 11, "#D6336C", "600")

arrow([(1080, 930), (1040, 930), (1040, 1042), (562, 1042)], "#0EA5A0")
txt(700, 1028, "⑩ 读 DWS 特征训练", 11, "#0EA5A0", "600")

arrow([(80, 1010), (62, 1010), (62, 596), (77, 596)], "#C6302B", dash="6 4")
txt(88, 756, "⑪ 热榜预热", 11, "#C6302B", "600")

# 图例
txt(60, 1122, "说明：① 库存扣减与限购在 Redis 内原子完成　② 扣减成功后投递 seckill-order　③ 消费端批量 50 条写 MySQL，唯一键幂等　"
              "④ 订单快照写 Mongo（读时先快照后降级）　⑤ 订单/库存查询　⑥ ES 检索（结果回填 Redis）　"
              "⑦ Flink 消费实时聚合　⑧ 窗口结果落 rt_* 表　⑨ Spark T+1 出 ADS 并回写　⑩⑪ 预测与预热",
    11, "#6B7A99")
add("</svg>")

svg = "\n".join(out)
here = os.path.dirname(os.path.abspath(__file__))
img_dir = os.path.abspath(os.path.join(here, "..", "..", "docs", "img"))
os.makedirs(img_dir, exist_ok=True)
with open(os.path.join(img_dir, "db-architecture.svg"), "w", encoding="utf-8") as f:
    f.write(svg)
with open(os.path.join(img_dir, "db-architecture.html"), "w", encoding="utf-8") as f:
    f.write(f'<!doctype html><html><head><meta charset="utf-8"><style>'
            f'html,body{{margin:0;padding:0;background:#F7F9FD}}</style></head>'
            f'<body>{svg}</body></html>')
print("svg:", os.path.join(img_dir, "db-architecture.svg"))
