# -*- coding: utf-8 -*-
"""
生成答辩 PPT：闪电购 FlashBuy
=============================
纯 python-pptx 绘制，不依赖模板；蓝白电商配色，与系统页面同源。
用法：python deploy/ppt/build_deck.py
输出：docs/闪电购-秒杀系统-答辩PPT.pptx
"""
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.util import Emu, Inches, Pt

# ---------------- 设计令牌 ----------------
BLUE = RGBColor(0x16, 0x54, 0xFF)
DEEP = RGBColor(0x0B, 0x2F, 0x8A)
INK = RGBColor(0x0D, 0x1B, 0x3E)
GRAY = RGBColor(0x6B, 0x7A, 0x99)
LIGHT = RGBColor(0xF2, 0xF5, 0xFB)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LINE = RGBColor(0xE4, 0xE9, 0xF4)
ORANGE = RGBColor(0xFF, 0x5A, 0x1F)
GREEN = RGBColor(0x0B, 0xB3, 0x7A)
CYAN = RGBColor(0x0E, 0xC6, 0xFF)
FONT = "微软雅黑"

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
IMG = os.path.join(ROOT, "docs", "img")
OUT = os.path.join(ROOT, "docs", "闪电购-秒杀系统-答辩PPT.pptx")

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]
PAGE = {"n": 0}


# ---------------- 基础工具 ----------------
def rect(slide, x, y, w, h, fill=None, line=None, radius=None, shape=MSO_SHAPE.RECTANGLE):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if radius is not None and shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(0.9)
    s.shadow.inherit = False
    return s


def text(slide, x, y, w, h, runs, size=14, color=INK, bold=False,
         align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, space_after=6, line_spacing=1.35):
    """runs 可以是字符串，也可以是 [(文字, 颜色, 字号, 粗体), ...] 的多段列表。"""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = 0
    tf.margin_top = tf.margin_bottom = 0
    paras = runs if isinstance(runs, list) else [runs]
    for i, item in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        p.line_spacing = line_spacing
        if isinstance(item, str):
            segs = [(item, color, size, bold)]
        else:
            segs = [item] if isinstance(item[0], str) and len(item) == 4 else item
            if segs and isinstance(segs[0], str):
                segs = [segs]
        for seg in segs:
            r = p.add_run()
            r.text = seg[0]
            r.font.size = Pt(seg[2] if len(seg) > 2 else size)
            r.font.bold = seg[3] if len(seg) > 3 else bold
            r.font.color.rgb = seg[1] if len(seg) > 1 else color
            r.font.name = FONT
    return tb


def slide_new(title, kicker=None, dark=False):
    """统一版式：左上角栏目名 + 主标题 + 细分隔线 + 页脚。"""
    s = prs.slides.add_slide(BLANK)
    PAGE["n"] += 1
    bg = DEEP if dark else WHITE
    rect(s, 0, 0, 13.333, 7.5, fill=bg)
    if not dark:
        rect(s, 0, 0, 13.333, 0.06, fill=BLUE)
    if kicker:
        text(s, 0.85, 0.55, 8, 0.3,
             kicker, size=11.5, color=CYAN if dark else BLUE, bold=True)
    text(s, 0.85, 0.86, 11.6, 0.55, title, size=26, bold=True,
         color=WHITE if dark else INK)
    rect(s, 0.85, 1.62, 11.63, 0.012, fill=RGBColor(0x2A, 0x4A, 0x9E) if dark else LINE)
    text(s, 0.85, 7.02, 8, 0.3,
         "闪电购 FlashBuy · 秒杀与高并发订单系统的混合存储实践",
         size=9.5, color=RGBColor(0x8F, 0xA6, 0xD8) if dark else GRAY)
    text(s, 12.0, 7.02, 0.5, 0.3, f"{PAGE['n']:02d}", size=10,
         color=RGBColor(0x8F, 0xA6, 0xD8) if dark else GRAY, align=PP_ALIGN.RIGHT)
    return s


def bullets(slide, x, y, w, items, size=13.5, gap=0.46, color=INK):
    """items: [(层级, 文本)]，0 级带方点，1 级缩进并降低对比。"""
    cy = y
    for level, txt in items:
        indent = 0 if level == 0 else 0.32
        if level == 0:
            rect(slide, x, cy + 0.13, 0.09, 0.09, fill=BLUE)
        else:
            rect(slide, x + 0.33, cy + 0.15, 0.07, 0.07, fill=RGBColor(0xB9, 0xC6, 0xE6))
        text(slide, x + 0.26 + indent, cy - 0.02, w - 0.26 - indent, 0.42, txt,
             size=size if level == 0 else size - 1.5,
             color=color if level == 0 else GRAY)
        cy += gap if level == 0 else gap - 0.06


def kpi(slide, x, y, w, h, value, unit, label, sub=None, accent=BLUE):
    rect(slide, x, y, w, h, fill=WHITE, line=LINE)
    rect(slide, x, y, w, 0.05, fill=accent)
    text(slide, x + 0.28, y + 0.3, w - 0.5, 0.6,
         [[(value, INK, 30, True), ("  " + unit, GRAY, 12, False)]], size=30)
    text(slide, x + 0.28, y + 0.95, w - 0.5, 0.3, label, size=11.5, color=GRAY)
    if sub:
        text(slide, x + 0.28, y + 1.28, w - 0.5, 0.3, sub, size=10, color=accent)


def table(slide, x, y, w, rows, col_widths, header=True, font=10.5, row_h=0.34,
          header_fill=DEEP, highlight_col=None):
    nrow, ncol = len(rows), len(rows[0])
    g = slide.shapes.add_table(nrow, ncol, Inches(x), Inches(y),
                               Inches(w), Inches(row_h * nrow))
    tbl = g.table
    for i, cw in enumerate(col_widths):
        tbl.columns[i].width = Inches(cw)
    for r in range(nrow):
        tbl.rows[r].height = Inches(row_h)
        for c in range(ncol):
            cell = tbl.cell(r, c)
            cell.text = str(rows[r][c])
            cell.margin_left = Inches(0.08)
            cell.margin_right = Inches(0.06)
            cell.margin_top = Inches(0.02)
            cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            cell.fill.solid()
            if header and r == 0:
                cell.fill.fore_color.rgb = header_fill
            else:
                cell.fill.fore_color.rgb = WHITE if r % 2 else LIGHT
            p = cell.text_frame.paragraphs[0]
            p.alignment = PP_ALIGN.CENTER if c > 0 else PP_ALIGN.LEFT
            for run in p.runs:
                run.font.size = Pt(font)
                run.font.name = FONT
                run.font.bold = (header and r == 0) or (highlight_col == c)
                run.font.color.rgb = WHITE if (header and r == 0) else INK
    return g


def picture(slide, name, x, y, w, h=None, caption=None, border=True):
    path = os.path.join(IMG, name)
    pic = slide.shapes.add_picture(path, Inches(x), Inches(y), width=Inches(w))
    if h:
        pic.height = Inches(h)
    if border:
        pic.line.color.rgb = LINE
        pic.line.width = Pt(1)
    if caption:
        text(slide, x, y + pic.height.inches + 0.1, w, 0.3, caption,
             size=9.5, color=GRAY, align=PP_ALIGN.CENTER)
    return pic


def chip(slide, x, y, w, label, color=BLUE, h=0.32, size=10):
    rect(slide, x, y, w, h, fill=RGBColor(0xEA, 0xEF, 0xFF), line=None,
         shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.4)
    text(slide, x, y + 0.05, w, 0.24, label, size=size, color=color,
         bold=True, align=PP_ALIGN.CENTER)


# =====================================================================
# S1 封面
# =====================================================================
s = prs.slides.add_slide(BLANK)
PAGE["n"] += 1
rect(s, 0, 0, 13.333, 7.5, fill=DEEP)
rect(s, 0, 0, 13.333, 7.5, fill=DEEP)
# 右上角光斑
for i, (cx, cy, d, alpha_col) in enumerate([
        (10.4, -1.4, 4.6, RGBColor(0x1B, 0x4B, 0xB8)),
        (11.9, 0.2, 3.2, RGBColor(0x17, 0x6B, 0xD8))]):
    c = rect(s, cx, cy, d, d, fill=alpha_col, shape=MSO_SHAPE.OVAL)
    c.fill.transparency = 0.55
# 闪电标记
bolt = s.shapes.add_shape(MSO_SHAPE.LIGHTNING_BOLT, Inches(0.92), Inches(1.22),
                          Inches(0.62), Inches(0.9))
bolt.fill.solid()
bolt.fill.fore_color.rgb = CYAN
bolt.line.fill.background()
bolt.shadow.inherit = False

text(s, 1.72, 1.25, 8, 0.4, "FLASH BUY  ·  大数据存储工程实践", size=12, color=CYAN, bold=True)
text(s, 0.92, 1.95, 10.5, 1.1, "闪电购：秒杀与高并发订单系统", size=44, bold=True, color=WHITE)
text(s, 0.92, 3.15, 10.5, 0.9, "基于六种存储的混合架构实践", size=28, bold=True,
     color=RGBColor(0xBF, 0xD4, 0xFF))
rect(s, 0.95, 4.15, 4.2, 0.02, fill=RGBColor(0x4A, 0x74, 0xD8))
text(s, 0.92, 4.4, 10.8, 1.2, [
    [("关键词　", RGBColor(0x8F, 0xA6, 0xD8), 13, False),
     ("Redis 原子扣减 · Kafka 削峰 · 幂等落库 · Mongo 快照 · ES 检索 · Hive 数仓 · Flink 实时 · LightGBM 预测",
      WHITE, 13, False)],
], size=13, line_spacing=1.7)
text(s, 0.92, 5.55, 5.6, 0.9, [
    [("组　　员　", GRAY, 12, False), ("A（在线链路）　B（数据与离线）", WHITE, 12, False)],
    [("数据规模　", GRAY, 12, False), ("979 万条业务数据 / 6.3 GB", WHITE, 12, False)],
], size=12, line_spacing=1.9)
text(s, 12.0, 7.02, 0.5, 0.3, "01", size=10, color=RGBColor(0x8F, 0xA6, 0xD8),
     align=PP_ALIGN.RIGHT)

# =====================================================================
# S2 目录
# =====================================================================
s = slide_new("汇报提纲", "CONTENTS")
items = [
    ("01", "选题与问题定义", "为什么选秒杀：三座大山与混合存储的必要性"),
    ("02", "总体架构与存储分工", "六种存储各承担什么不可替代的负载"),
    ("03", "数据规模与倾斜构造", "979 万条 · 热点 Key · 单调键 · 大 value"),
    ("04", "核心功能与实验结果", "M1–M6：秒杀、检索、对账、大屏、数仓、预测"),
    ("05", "压测、降级与协议验证", "2,861 单/秒 · 均匀 vs 倾斜 · binlog 与 KRaft"),
    ("06", "系统演示与局限改进", "双页面演示 · 生产化差距 · 后续工作"),
]
for i, (no, name, desc) in enumerate(items):
    col, row = i % 2, i // 2
    x = 0.85 + col * 6.0
    y = 2.1 + row * 1.55
    text(s, x, y, 0.8, 0.5, no, size=22, bold=True, color=RGBColor(0xC9, 0xD8, 0xFA))
    text(s, x + 0.72, y, 4.9, 0.4, name, size=16, bold=True, color=INK)
    text(s, x + 0.72, y + 0.42, 4.9, 0.4, desc, size=11, color=GRAY)
    rect(s, x + 0.72, y + 0.95, 4.6, 0.008, fill=LINE)

# =====================================================================
# S3 选题与问题
# =====================================================================
s = slide_new("选题：为什么是秒杀", "01 · 选题与问题定义")
bullets(s, 0.85, 1.95, 6.3, [
    (0, "指导书推荐方向第 1 项：秒杀、高并发订单系统"),
    (1, "关键词是「大数据存储」而非「管理系统」：异构存储、海量数据、高并发读写"),
    (0, "秒杀同时踩中三类存储难题"),
    (1, "一致性：Redis 扣减与 MySQL 落库之间必然有窗口"),
    (1, "吞吐：峰值是均值的上百倍，写路径不能同步"),
    (1, "倾斜：80% 流量打到 1% 的商品上"),
], size=13)
# 三座大山
for i, (t, d, c) in enumerate([
        ("超卖", "库存被同时扣成负数", ORANGE),
        ("重复", "同一请求被消费多次", RGBColor(0xF5, 0xA5, 0x24)),
        ("热点", "单 key / 单分区被打爆", BLUE)]):
    x = 7.55
    y = 1.95 + i * 1.45
    rect(s, x, y, 4.9, 1.15, fill=LIGHT, line=LINE)
    rect(s, x, y, 0.06, 1.15, fill=c)
    text(s, x + 0.32, y + 0.18, 4.2, 0.4, t, size=16, bold=True, color=INK)
    text(s, x + 0.32, y + 0.66, 4.3, 0.4, d, size=11.5, color=GRAY)
text(s, 7.55, 6.3, 5.0, 0.5, "本项目的目标：用可复现的实验逐一证伪这三座大山",
     size=11.5, color=BLUE, bold=True)

# =====================================================================
# S4 总体架构
# =====================================================================
s = slide_new("总体架构：六层协作", "02 · 总体架构与存储分工")

def layer(y, label, items, color):
    text(s, 0.85, y + 0.12, 1.5, 0.3, label, size=11, color=GRAY, bold=True)
    x = 2.3
    w = (10.9 - 0.14 * (len(items) - 1)) / len(items)
    for it in items:
        rect(s, x, y, w, 0.62, fill=LIGHT, line=LINE)
        rect(s, x, y, 0.05, 0.62, fill=color)
        text(s, x + 0.16, y + 0.16, w - 0.24, 0.34, it, size=10.5, color=INK, bold=True)
        x += w + 0.14

layer(1.95, "① 接入层", ["秒杀页", "运营中台", "REST API"], BLUE)
layer(2.72, "② 服务层", ["Spring Boot", "Lua 扣减脚本", "降级开关", "对账任务"], BLUE)
layer(3.49, "③ 缓存 / 消息", ["Redis 7.2", "Kafka 3.7 KRaft"], CYAN)
layer(4.26, "④ 在线存储", ["MySQL 8.0 主从", "MongoDB 分片", "Elasticsearch"], GREEN)
layer(5.03, "⑤ 计算链路", ["Flink 窗口聚合", "Spark ETL", "LightGBM 训练"], ORANGE)
layer(5.80, "⑥ 离线存储", ["HDFS", "Hive ODS/DWD/DWS/ADS"], RGBColor(0x8B, 0x5C, 0xF6))
text(s, 0.85, 6.62, 11.6, 0.35,
     "写路径：页面 → Redis 原子扣减 → Kafka 排队 → 批量幂等落库 → 实时/离线加工 → 大屏与报表",
     size=11, color=GRAY)

# =====================================================================
# S5 存储分工论证
# =====================================================================
s = slide_new("存储分工：每种都不可替代", "02 · 存储分工论证（必做 1）")
rows = [
    ["存储", "不可替代的负载", "数据量", "换掉会怎样"],
    ["Redis 7.2", "库存原子扣减 + 限购标记（Lua）", "10 万级库存计数", "MySQL 行锁把 TPS 压到数百"],
    ["MySQL 8.0", "订单事实表 + 唯一约束幂等", "636 万行", "Mongo 无跨文档事务与唯一键"],
    ["Kafka 3.7", "削峰排队 + 位点重放", "日增万级", "同步写库，P99 从 60ms 涨到数百 ms"],
    ["MongoDB 7", "订单大 value 快照（6.4KB/条）", "92.75 万条 / 5.7GB", "JSON 大字段拖垮 buffer pool"],
    ["Elasticsearch", "中文分词检索 + 类目价格过滤", "20 万条", "LIKE 全表扫约 1.2 秒"],
    ["HDFS + Hive", "列存 + 分区裁剪的离线分层", "DWD 373 万行 / 362 分区", "离线聚合抢占在线库 IO"],
]
table(s, 0.85, 1.95, 11.63, rows, [1.55, 4.0, 2.35, 3.73], font=10, row_h=0.62)
text(s, 0.85, 6.55, 11.6, 0.4,
     "→ 六种存储没有一种是「为了凑数」：去掉任意一个，对应的能力（不超卖 / 不丢单 / 详情可读 / 搜得到 / 跑得动报表）立刻消失",
     size=11, color=BLUE, bold=True)

# =====================================================================
# S6 数据规模与倾斜
# =====================================================================
s = slide_new("数据：979 万条，且刻意做出倾斜", "03 · 数据规模与倾斜构造")
kpi(s, 0.85, 1.95, 2.75, 1.75, "979", "万条", "业务数据总量", "约 6.3 GB", BLUE)
kpi(s, 3.78, 1.95, 2.75, 1.75, "636", "万行", "MySQL 落库行数", "orders 192.8 万", GREEN)
kpi(s, 6.71, 1.95, 2.75, 1.75, "92.7", "万条", "Mongo 订单快照", "平均 6.4 KB/条", CYAN)
kpi(s, 9.64, 1.95, 2.75, 1.75, "20", "万条", "ES 商品索引", "分词检索", RGBColor(0x8B, 0x5C, 0xF6))

rows = [
    ["倾斜类型", "构造方式", "实测结果"],
    ["热点 Key（Zipf）", "商品销量按幂律采样", "Top1 SKU 占 8.83%；Top1% SKU 覆盖 60.86% 订单"],
    ["单调键", "order_no 雪花号随时间递增", "17356608183650000 → 17984695748680000"],
    ["大 value", "订单快照内嵌商品明细数组", "avgObjSize 6,438 B，单文档可达 20 KB+"],
]
table(s, 0.85, 4.05, 11.63, rows, [2.5, 4.4, 4.73], font=10.5, row_h=0.66)
text(s, 0.85, 6.6, 11.6, 0.4,
     "数据来源：基于公开电商数据集（Olist）的真实分布采样放大，保留真实业务形态",
     size=10.5, color=GRAY)

# =====================================================================
# S7 M1 秒杀链路
# =====================================================================
s = slide_new("M1 秒杀：一条请求的五个动作", "04 · 核心功能")
steps = [
    ("① 校验", "requestId 去重\n限购标记检查"),
    ("② 扣减", "Redis Lua\n判断+自减+打标\n单 key 原子"),
    ("③ 返回", "立刻返回 QUEUED\norderNo 单调递增"),
    ("④ 排队", "Kafka 削峰\n三消费者并行"),
    ("⑤ 落库", "批量 50 条\n唯一键幂等"),
]
x = 0.85
for i, (t, d) in enumerate(steps):
    rect(s, x, 1.95, 2.2, 1.5, fill=LIGHT, line=LINE)
    text(s, x + 0.2, 2.08, 1.9, 0.35, t, size=15, bold=True, color=BLUE)
    text(s, x + 0.2, 2.5, 1.9, 0.9, d, size=10, color=GRAY, line_spacing=1.5)
    if i < 4:
        text(s, x + 2.22, 2.55, 0.3, 0.4, "→", size=16, color=RGBColor(0x9F, 0xB4, 0xE0))
    x += 2.42

bullets(s, 0.85, 3.72, 5.6, [
    (0, "先扣 Redis 再发消息：把「是否卖出去」的判断放在内存"),
    (1, "Lua 保证判断与自减不可分割，从根上消灭超卖"),
    (0, "orderNo 单调递增，便于按时间范围查询与分片路由"),
    (1, "实测 1.735e16 → 1.798e16，与 create_time 同向"),
    (0, "唯一键幂等：重复投递只落一行"),
], size=12, gap=0.62)
rect(s, 6.85, 3.62, 5.63, 2.95, fill=RGBColor(0x0D, 0x1B, 0x3E))
text(s, 7.1, 3.82, 5.2, 2.6, [
    [("// 库存扣减：一段 Lua 决定不超卖", RGBColor(0x8F, 0xA6, 0xD8), 10, False)],
    [("local stock = tonumber(redis.call('GET', KEYS[1]))", RGBColor(0xE6, 0xE9, 0xF0), 10, False)],
    [("if stock <= 0 then return -1 end", RGBColor(0xE6, 0xE9, 0xF0), 10, False)],
    [("if redis.call('EXISTS', KEYS[2]) == 1 then return -2 end", RGBColor(0xE6, 0xE9, 0xF0), 10, False)],
    [("redis.call('DECR', KEYS[1])", RGBColor(0x8B, 0xE3, 0xC0), 10, False)],
    [("redis.call('SET', KEYS[2], '1', 'EX', 86400)", RGBColor(0x8B, 0xE3, 0xC0), 10, False)],
    [("return stock - 1", RGBColor(0x8B, 0xE3, 0xC0), 10, False)],
], size=10, line_spacing=1.62)

# =====================================================================
# S8 M1 实验结果
# =====================================================================
s = slide_new("M1 实验：0 超卖、0 重复", "04 · 实验结果")
kpi(s, 0.85, 1.95, 2.75, 1.65, "0", "条", "超卖订单", "Redis + MySQL 双向核对", GREEN)
kpi(s, 3.78, 1.95, 2.75, 1.65, "1", "行", "重复 requestId 落库", "唯一键拦截", GREEN)
kpi(s, 6.71, 1.95, 2.75, 1.65, "100", "%", "库存账实一致", "diff = 0", GREEN)
kpi(s, 9.64, 1.95, 2.75, 1.65, "3,200", "次", "并发请求样本", "32 并发压测", BLUE)

rect(s, 0.85, 3.85, 6.1, 2.85, fill=RGBColor(0x0D, 0x1B, 0x3E))
text(s, 1.1, 4.02, 5.6, 2.5, [
    [("[WARMUP] 活动 1 预热 20 个 SKU，总库存 3757", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
    [("[ORDER ] user=970001 code=0 orderNo=17984635417720000 QUEUED 93ms", RGBColor(0xD9, 0xE2, 0xF2), 9.5, False)],
    [("[ORDER ] 同一 requestId 重放 → code=1002 重复下单", RGBColor(0xFF, 0xC1, 0x9B), 9.5, False)],
    [("[ORDER ] 同一用户再抢 → code=1003 该商品限购一件", RGBColor(0xFF, 0xC1, 0x9B), 9.5, False)],
    [("[CONSUME] 批次 2 条，新增 0 条，耗时 33 ms", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
    [("[RECONCILE] activity=1 差异 0 项，耗时 86 ms", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
], size=9.5, line_spacing=1.85)

rows = [
    ["校验维度", "结论"],
    ["Redis 余量 + 已售 = 备货", "3,757 = 3,752 + 5 ✓"],
    ["重复请求", "第 2 次直接 1002 拦截"],
    ["同用户多抢", "1003 限购拦截"],
    ["消费端重复消息", "新增 0 条，未产生脏数据"],
]
table(s, 7.15, 3.85, 5.33, rows, [2.75, 2.58], font=9.5, row_h=0.55)

# =====================================================================
# S9 M2 + M3
# =====================================================================
s = slide_new("M2 检索 · M3 详情与对账", "04 · 核心功能")
text(s, 0.85, 1.9, 5.5, 0.35, "M2　ES 倒排 + Redis 结果缓存", size=14, bold=True, color=BLUE)
bullets(s, 0.85, 2.35, 5.4, [
    (0, "keyword=garden → 5,845 条，毫秒级返回"),
    (0, "类目 + 价格区间 → 806 条"),
    (1, "standard 分词器不切下划线，改用 pattern_replace 自定义分词"),
    (0, "二次相同查询命中 Redis，不再打 ES"),
], size=12, gap=0.5)

text(s, 6.9, 1.9, 5.5, 0.35, "M3　详情读快照 · 对账四路比对", size=14, bold=True, color=GREEN)
bullets(s, 6.9, 2.35, 5.4, [
    (0, "详情：MySQL 事实 + Mongo 快照，读快照 4 ms"),
    (0, "对账：Redis 库存 / MySQL 订单 / Mongo 快照 / Kafka 位点"),
    (1, "自动补齐缺失快照 200 条，diffCount=0"),
    (0, "超时未支付订单自动取消（timeoutOrders 统计）"),
], size=12, gap=0.5)

rows = [
    ["对账字段", "实测值", "含义"],
    ["presetStock / redisRemain", "95,300 / 94,351", "备货与剩余"],
    ["mysqlOrders", "949", "已落库订单"],
    ["stockDiff", "0", "库存账实差"],
    ["snapshotMissing → repaired", "200 → 200", "快照补齐"],
    ["consistent / elapsedMs", "true / 264 ms", "整体一致"],
]
table(s, 0.85, 4.6, 11.63, rows, [4.0, 3.6, 4.03], font=10, row_h=0.42)

# =====================================================================
# S10 压测结果
# =====================================================================
s = slide_new("压测：2,861 单/秒，P99 177 ms", "05 · 压测与演练（必做 3）")
rows = [
    ["并发", "请求数", "TPS", "P50", "P95", "P99", "成功率", "售罄率"],
    ["32", "3,200", "600", "58.8 ms", "77.3 ms", "90.5 ms", "100%", "0%"],
    ["128", "12,800", "1,777", "68.0 ms", "100.9 ms", "154.0 ms", "97.5%", "2.5%"],
    ["256", "25,600", "2,861", "80.7 ms", "—", "177.5 ms", "98.1%", "1.9%"],
]
table(s, 0.85, 1.95, 11.63, rows, [1.3, 1.8, 1.5, 1.6, 1.7, 1.6, 1.6, 1.53],
      font=10.5, row_h=0.55, highlight_col=2)

kpi(s, 0.85, 4.15, 3.7, 1.55, "1,100-1,800", "条/秒", "Kafka 消费落库速率", "batch=50，3 消费者", GREEN)
kpi(s, 4.75, 4.15, 3.7, 1.55, "0", "积压", "压测后 LAG", "8 秒内追平", GREEN)
kpi(s, 8.65, 4.15, 3.83, 1.55, "82.6", "ms/批", "单批 50 条落库耗时", "MySQL 批量写入", ORANGE)

bullets(s, 0.85, 5.95, 11.6, [
    (0, "TPS 随并发近似线性增长（600 → 1,777 → 2,861），说明服务端尚未跑满，压测端先到瓶颈"),
    (0, "瓶颈定位：MySQL 批量 insert（单批 82.6 ms）> Redis 单 key 排队 > Flink（每秒几十条，非瓶颈）"),
], size=11.5, gap=0.42)

# =====================================================================
# S11 均匀 vs 倾斜
# =====================================================================
s = slide_new("对比验证：均匀 vs 倾斜", "05 · 2 人组加项（要求 7）")
rows = [
    ["场景", "TPS", "P50", "P99", "成功率", "售罄率"],
    ["均匀（20 SKU 均摊）", "600", "58.8 ms", "90.5 ms", "100%", "0%"],
    ["倾斜（80% 打单个热点）", "1,694", "16.1 ms", "60.5 ms", "100%", "0%"],
    ["倾斜 + 热点库存仅 300 件", "2,022", "11.0 ms", "74.2 ms", "29.6%", "70.4%"],
]
table(s, 0.85, 1.95, 11.63, rows, [4.0, 1.7, 1.6, 1.7, 1.5, 1.13],
      font=10.5, row_h=0.55, highlight_col=5)

text(s, 0.85, 4.15, 11.6, 0.4, "三条结论（均可复现，原始日志在 docs/bench/*.csv）",
     size=12, bold=True, color=BLUE)
bullets(s, 0.85, 4.6, 11.6, [
    (0, "倾斜在「延迟」上反而更快：扣减落在同一个 Redis key，消息落在同一个 Kafka 分区，批量更充分"),
    (1, "P50 从 58.8 ms 降到 16.1 ms，TPS 提升 2.8 倍——因为少了很多 key / 分区的切换与散列"),
    (0, "倾斜真正的代价在「容量与串行化」：300 件库存在 1 秒内被扣空，之后 70.4% 请求只能快速失败"),
    (1, "单 key / 单分区无法横向扩展，扩容只能靠库存分桶（把 1 个热点拆成 N 个桶）"),
], size=12, gap=0.52)

# =====================================================================
# S12 降级与故障演练
# =====================================================================
s = slide_new("降级与故障演练", "05 · 必做 3：一次降级或故障演练")
text(s, 0.85, 1.9, 5.4, 0.35, "① 开关降级（redis_down）", size=13.5, bold=True, color=ORANGE)
rect(s, 0.85, 2.35, 5.4, 2.4, fill=RGBColor(0x0D, 0x1B, 0x3E))
text(s, 1.05, 2.5, 5.0, 2.1, [
    [("POST /api/admin/degrade?mode=redis_down", RGBColor(0x8F, 0xA6, 0xD8), 9.5, False)],
    [("→ 下单返回 code=2001「系统繁忙」 耗时 3 ms", RGBColor(0xFF, 0xC1, 0x9B), 9.5, False)],
    [("POST /api/admin/degrade?mode=none", RGBColor(0x8F, 0xA6, 0xD8), 9.5, False)],
    [("→ 再次下单 code=0 成功，无需重启服务", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
], size=9.5, line_spacing=1.9)

text(s, 6.9, 1.9, 5.4, 0.35, "② 真实故障注入（停 mongos）", size=13.5, bold=True, color=BLUE)
rect(s, 6.9, 2.35, 5.58, 2.4, fill=RGBColor(0x0D, 0x1B, 0x3E))
text(s, 7.1, 2.5, 5.2, 2.1, [
    [("正常：详情 27 ms，snapshotAvailable=true", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
    [("docker stop fb-mongo-mongos", RGBColor(0x8F, 0xA6, 0xD8), 9.5, False)],
    [("→ 519 ms 后返回 snapshotAvailable=false", RGBColor(0xFF, 0xC1, 0x9B), 9.5, False)],
    [("→ 只返回 MySQL 部分，页面不报错、不白屏", RGBColor(0xFF, 0xC1, 0x9B), 9.5, False)],
    [("docker start … → 27 ms，自动恢复", RGBColor(0x8B, 0xE3, 0xC0), 9.5, False)],
], size=9.5, line_spacing=1.8)

rows = [
    ["演练目标", "结果"],
    ["故障时不拖垮整条链路", "Mongo 超时 500 ms 硬降级，主流程照常返回"],
    ["恢复后自动回补", "对账补齐 200 条快照，consistent=true"],
    ["可现场演示、可恢复", "开关与容器两种注入方式都不需改代码"],
]
table(s, 0.85, 5.05, 11.63, rows, [4.2, 7.43], font=10.5, row_h=0.45)

# =====================================================================
# S13 分布式协议
# =====================================================================
s = slide_new("分布式协议 ↔ 实验现象", "05 · 必做 4")
text(s, 0.85, 1.9, 5.6, 0.35, "MySQL binlog 主从复制", size=14, bold=True, color=BLUE)
rows = [
    ["观察点", "实测"],
    ["Replica_IO_Running", "Yes"],
    ["Replica_SQL_Running", "Yes"],
    ["Seconds_Behind_Source", "0"],
    ["主库写入 → 从库可见", "3 秒内出现"],
    ["Last_SQL_Errno", "0"],
]
table(s, 0.85, 2.35, 5.6, rows, [3.2, 2.4], font=10, row_h=0.44)

text(s, 6.9, 1.9, 5.6, 0.35, "Kafka KRaft（Raft 变体）元数据仲裁", size=14, bold=True, color=GREEN)
rows2 = [
    ["字段", "值", "协议含义"],
    ["LeaderId", "1", "当前 leader"],
    ["LeaderEpoch", "1", "Raft 任期"],
    ["HighWatermark", "28,429", "多数派已提交位点"],
    ["MaxFollowerLag", "0", "follower 无滞后"],
    ["CurrentVoters", "[1]", "单 voter 即自身 quorum"],
]
table(s, 6.9, 2.35, 5.58, rows2, [2.0, 1.35, 2.23], font=9.5, row_h=0.44)

text(s, 0.85, 5.35, 11.6, 0.95, [
    [("现象解释　", BLUE, 12, True),
     ("IO 线程拉取 binlog、SQL 线程重放，Seconds_Behind_Source=0 表示重放无积压；"
      "KRaft 的 LeaderEpoch 即任期、HighWatermark 是多数派确认位点，MaxFollowerLag=0 说明复制无滞后。"
      "两者共同印证：副本数与 quorum 决定可用性——本项目单副本部署，故不做「杀主自动切换」的伪演示。", INK, 11.5, False)],
], size=11.5, line_spacing=1.75)

# =====================================================================
# S14 M4 Flink
# =====================================================================
s = slide_new("M4 实时大屏：Kafka → Flink → 页面", "04 · 核心功能（选做 2）")
bullets(s, 0.85, 1.95, 6.0, [
    (0, "两个作业常驻：1 分钟 GMV 聚合 + 5 分钟 SKU 热榜"),
    (0, "source 用 raw + JSON_VALUE 解析，规避 Flink SQL 列名转小写导致字段全空"),
    (0, "窗口用处理时间：大屏关心「当前这批流量」，历史回放会把窗口拖很久不触发"),
    (0, "结果写入 MySQL 结果表，页面 3 秒轮询；超过阈值判定 stale 并提示检查 Flink"),
], size=12.5, gap=0.55)
kpi(s, 0.85, 4.55, 2.7, 1.5, "2", "个", "Flink 作业 RUNNING", "各 2 个 task", BLUE)
kpi(s, 3.73, 4.55, 2.7, 1.5, "2,358", "元", "1 分钟窗口 GMV", "24 单 / 8 个 SKU", GREEN)
kpi(s, 6.6, 4.55, 2.7, 1.5, "56", "秒", "数据延迟", "stale=false", CYAN)

picture(s, "ui-flink-dag.png", 9.5, 1.9, 3.0, caption="Flink 算子链：Source → 窗口聚合 → Sink")

# =====================================================================
# S15 M5 数仓
# =====================================================================
s = slide_new("M5 离线数仓：Hive + Spark 四层", "04 · 核心功能（选做 1）")
layers = [
    ("ODS", "原始 CSV / JSONL，按 dt 分区，可重放", "orders 192.8 万 · 行为 250 万"),
    ("DWD", "清洗宽表，Parquet + Snappy 列存", "373 万行 / 362 分区"),
    ("DWS", "SKU 日销售汇总，供模型取特征", "180 万行"),
    ("ADS", "GMV 日报 / 漏斗 / 类目榜，回写 MySQL", "日报 362 天"),
]
for i, (name, desc, metric) in enumerate(layers):
    y = 1.95 + i * 1.12
    rect(s, 0.85, y, 7.4, 0.95, fill=LIGHT, line=LINE)
    rect(s, 0.85, y, 0.06, 0.95, fill=[BLUE, CYAN, GREEN, ORANGE][i])
    text(s, 1.1, y + 0.12, 1.0, 0.35, name, size=15, bold=True, color=INK)
    text(s, 2.1, y + 0.14, 3.6, 0.35, desc, size=10.5, color=GRAY)
    text(s, 5.9, y + 0.14, 2.2, 0.35, metric, size=10.5, color=BLUE, bold=True)
    if i < 3:
        text(s, 4.3, y + 0.92, 0.4, 0.25, "↓", size=12, color=GRAY)

rect(s, 8.6, 1.95, 3.88, 4.35, fill=RGBColor(0x0D, 0x1B, 0x3E))
text(s, 8.82, 2.12, 3.5, 4.0, [
    [("分区裁剪证据（EXPLAIN）", RGBColor(0x8F, 0xA6, 0xD8), 10, False)],
    [("PartitionFilters:", CYAN, 10, False)],
    [("  dt=2025-11-20", RGBColor(0x8B, 0xE3, 0xC0), 10, False)],
    [("只扫 1 个分区目录", RGBColor(0xD9, 0xE2, 0xF2), 10, False)],
    [("", WHITE, 10, False)],
    [("ADS 回写 MySQL", RGBColor(0x8F, 0xA6, 0xD8), 10, False)],
    [("2025-12-31  GMV 203,048.40 / 2,221 单", RGBColor(0xE6, 0xE9, 0xF0), 9.5, False)],
    [("2025-12-30  GMV  84,248.85 / 1,073 单", RGBColor(0xE6, 0xE9, 0xF0), 9.5, False)],
], size=10, line_spacing=1.9)
text(s, 0.85, 6.5, 11.6, 0.4,
     "说明：Hive 负责元数据与 DDL，实际执行交给同 LOCATION 上的 Spark SQL（容器内 MR LocalJobRunner 不可用，16G 内存也不适合再起 YARN）",
     size=10, color=GRAY)

# =====================================================================
# S16 M6 机器学习
# =====================================================================
s = slide_new("M6 热度预测：LightGBM → Redis 预热", "04 · 核心功能（选做 3）")
bullets(s, 0.85, 1.95, 6.1, [
    (0, "特征来自 DWS：近 7 日成交、加购率、曝光量、类目、价格带"),
    (0, "目标：预测次日各 SKU 支付单量，产出 Top-N 热门榜"),
    (0, "结果写入 Redis（ml:hot:sku / ml:pred:*），供大屏与提前备货"),
    (1, "回归指标诚实汇报：MAE 略逊 Ridge（生成数据日成交近似独立同分布）"),
    (0, "真正有效的是排序能力：Top20 命中率 87.9%，Spearman 0.61"),
], size=12.5, gap=0.58)
kpi(s, 0.85, 4.95, 3.7, 1.45, "87.9", "%", "Top20 命中率", "排序而非拟合", GREEN)
kpi(s, 4.75, 4.95, 3.7, 1.45, "0.61", "", "Spearman 秩相关", "预测榜与真实榜", BLUE)
kpi(s, 8.65, 4.95, 3.83, 1.45, "573.7", "单", "榜首预测成交", "sku 131598", ORANGE)
text(s, 8.65, 0.0, 0.1, 0.1, "", size=1)

# =====================================================================
# S17-18 系统演示
# =====================================================================
s = slide_new("系统演示（一）秒杀页", "06 · 演示")
picture(s, "ec-shop-1.png", 0.85, 1.9, 7.35)
for i, (t, d) in enumerate([
        ("限时秒杀主视觉", "蓝色渐变横幅 + 距本档结束倒计时"),
        ("真实商品卡", "标题/类目/价格取自 MySQL 主键点查接口"),
        ("库存可视化", "已抢 35 件 / 剩余 3722 件，实时同步 Redis"),
        ("服务保障", "正品 · 闪电发货 · 极速退款 · 7 天无理由")]):
    y = 2.0 + i * 1.15
    rect(s, 8.55, y, 0.06, 0.62, fill=BLUE)
    text(s, 8.75, y, 3.7, 0.3, t, size=12, bold=True, color=INK)
    text(s, 8.75, y + 0.32, 3.75, 0.4, d, size=10, color=GRAY)

s = slide_new("系统演示（二）运营中台", "06 · 演示")
picture(s, "ec-dash-1.png", 0.85, 1.9, 6.4)
picture(s, "ec-dash-2.png", 7.55, 1.9, 4.9)

# =====================================================================
# S19 局限与改进
# =====================================================================
s = slide_new("局限与改进：边界要讲清楚", "06 · 工程诚实度")
rows = [
    ["真实场景", "现状会怎样", "生产需要补什么"],
    ["10 万 QPS 级秒杀", "单 Redis 单 key 排队，实测 2,861 单/秒", "库存分桶 + 网关限流 + 多实例"],
    ["Redis 挂掉", "降级返回 2001，等于全站不可下单", "Cluster / Sentinel + 本地兜底"],
    ["Kafka broker 挂掉", "单副本 rf=1，消息直接丢", "3 broker + rf=3 + min.insync=2"],
    ["MySQL 主库挂掉", "异步复制，写入中断", "半同步插件 + MHA/Orchestrator 自动切主"],
    ["订单表上亿", "单表索引退化、DDL 锁表", "按 user_id 分库分表 + 按月归档"],
    ["Flink 重启", "未开 checkpoint，窗口会丢一段", "checkpoint + 事件时间 + 幂等 sink"],
]
table(s, 0.85, 1.95, 11.63, rows, [3.3, 4.2, 4.13], font=10, row_h=0.58)
text(s, 0.85, 6.45, 11.6, 0.45,
     "答辩口径：本项目把秒杀的核心难点（超卖 / 重复 / 热点 / 最终一致）用可复现实验做透，同时明确单机部署的能力边界",
     size=11, color=BLUE, bold=True)

# =====================================================================
# S20 总结
# =====================================================================
s = slide_new("总结与后续工作", "07 · 收尾", dark=True)
cols = [
    ("做了什么", ["六种存储各司其职", "M1–M6 六个跨库功能", "979 万条含倾斜数据", "2,861 单/秒压测 + 降级演练"]),
    ("证明了什么", ["0 超卖、0 重复落库", "均匀/倾斜差异可量化", "binlog 与 KRaft 行为可观测", "离线与实时结果可对上"]),
    ("接下来做什么", ["库存分桶 + 多副本", "checkpoint 与幂等 sink", "Prometheus 监控与告警", "补写 25 页课程报告"]),
]
for i, (title, items) in enumerate(cols):
    x = 0.85 + i * 4.05
    rect(s, x, 1.95, 3.7, 3.4, fill=RGBColor(0x14, 0x2E, 0x6B), line=RGBColor(0x2A, 0x4A, 0x9E))
    text(s, x + 0.3, 2.12, 3.1, 0.4, title, size=15, bold=True, color=CYAN)
    cy = 2.62
    for it in items:
        rect(s, x + 0.3, cy + 0.1, 0.08, 0.08, fill=CYAN)
        text(s, x + 0.52, cy - 0.04, 2.9, 0.4, it, size=10.5, color=WHITE)
        cy += 0.62
text(s, 0.85, 5.75, 11.6, 0.9, [
    [("感谢各位老师，请批评指正", RGBColor(0xBF, 0xD4, 0xFF), 22, True)],
    [("演示地址：localhost:8088/index.html（秒杀页） · /dashboard.html（运营中台）", GRAY, 11, False)],
], size=22, line_spacing=1.9)

prs.save(OUT)
print("saved:", OUT)
print("slides:", len(prs.slides.__iter__.__self__._sldIdLst))
