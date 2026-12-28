// =====================================================================
// B-3 分片键对比实验：hashed(_id) vs range(order_no)
// 输出两个集合在各分片上的文档数与体积分布，以及同一类查询的耗时差异。
// =====================================================================
const s = db.getSiblingDB("seckill");

function report(name) {
  print("\n========== " + name + " ==========");
  const st = s.getCollection(name).stats();
  print("文档数: " + st.count + " | 平均大小: " + Math.round(st.avgObjSize) + "B | 分片键: "
    + JSON.stringify(st.shardKey));
  const dist = s.getCollection(name).getShardDistribution();
  print(dist);
}

report("snap_hashed");
report("snap_range");

// 范围查询耗时：range 分片键能裁剪到单个分片，hashed 必须广播到所有分片
function probe(name, label) {
  const t0 = Date.now();
  const r = s.getCollection(name).find({
    order_no: { $gte: 17356608183650000, $lt: 17356610000000000 }
  }).limit(100).toArray();
  print(label + " 范围查询: " + r.length + " 条, " + (Date.now() - t0) + "ms");
}

print("\n========== 范围查询对比 ==========");
probe("snap_hashed", "hashed");
probe("snap_range", "range");

// 单点查询：两者都靠 _id/order_no 索引，差距不大
function pointProbe(name, label) {
  const t0 = Date.now();
  s.getCollection(name).findOne({ order_no: 17356608183650000 });
  print(label + " 单点查询: " + (Date.now() - t0) + "ms");
}

print("\n========== 单点查询对比 ==========");
pointProbe("snap_hashed", "hashed");
pointProbe("snap_range", "range");
