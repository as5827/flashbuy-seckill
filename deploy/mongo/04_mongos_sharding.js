// =====================================================================
// 在 mongos 上执行：注册分片 + 建集合 + 分片键策略 + 索引
// 业务集合 order_snapshot 不做分片（数据量与查询模式不需要），
// 分片键对比实验用 snap_hashed / snap_range 两个集合。
// =====================================================================
const admin = db.getSiblingDB("admin");

// 1) 注册两个分片
try {
  admin.runCommand({ addShard: "sh1/fb-mongo-shard1:27017" });
} catch (e) { print("sh1 已存在或添加失败: " + e.message); }
try {
  admin.runCommand({ addShard: "sh2/fb-mongo-shard2:27017" });
} catch (e) { print("sh2 已存在或添加失败: " + e.message); }

// 2) 开启分片
admin.runCommand({ enableSharding: "seckill" });

const s = db.getSiblingDB("seckill");

// 3) 业务集合：订单快照（变长嵌套 + 大 value，M1/M3 使用）
s.order_snapshot.createIndex({ order_no: 1 }, { unique: true, name: "uk_order_no" });
s.order_snapshot.createIndex({ user_id: 1, create_time: -1 }, { name: "idx_user_time" });
s.order_snapshot.createIndex({ activity_id: 1 }, { name: "idx_activity" });

// 4) 分片键对比实验集合
//    hashed：_id 散列 -> chunk 均匀散布，写入分散但范围查询要广播到所有分片
//    range ：order_no -> 单调递增，写入全部落在末位 chunk，范围查询能裁剪到单分片
s.snap_hashed.createIndex({ order_no: 1 });
admin.runCommand({
  shardCollection: "seckill.snap_hashed",
  key: { _id: "hashed" }
});

admin.runCommand({
  shardCollection: "seckill.snap_range",
  key: { order_no: 1 }
});

// 5) 输出结果
print("分片状态: " + JSON.stringify(admin.runCommand({ listShards: 1 }).shards.map(x => x._id)));
print("集合列表: " + JSON.stringify(s.getCollectionNames()));
