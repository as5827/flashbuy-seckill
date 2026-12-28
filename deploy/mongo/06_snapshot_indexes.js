// =====================================================================
// 订单快照索引重建
// 注意：mongoimport --drop 会连同集合的索引一起删除，
//      导入结束后必须重建，否则所有按 order_no 的查询都会退化成全集合扫描。
// =====================================================================
const s = db.getSiblingDB("seckill");
const col = s.order_snapshot;

function build(label, spec, options) {
  const t0 = Date.now();
  try {
    col.createIndex(spec, options || {});
    print(label + " 建立成功 " + (Date.now() - t0) + "ms");
  } catch (e) {
    print(label + " 失败: " + e.message);
    // 唯一索引失败（存在重复 order_no）时退回普通索引，保证查询可用
    if (options && options.unique) {
      col.createIndex(spec, { name: options.name });
      print(label + " 已退化为普通索引");
    }
  }
}

build("uk_order_no", { order_no: 1 }, { unique: true, name: "uk_order_no" });
build("idx_user_time", { user_id: 1, create_time: -1 }, { name: "idx_user_time" });
build("idx_activity", { activity_id: 1 }, { name: "idx_activity" });

print("当前索引: " + JSON.stringify(col.getIndexes().map(i => i.name)));

// 索引可用性复测
const t0 = Date.now();
col.find({ order_no: 17984582701710000 }, { order_no: 1 }).toArray();
print("索引后单条查询耗时: " + (Date.now() - t0) + "ms");
