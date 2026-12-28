// 延迟探针：定位对账慢在哪个 Mongo 操作上
const s = db.getSiblingDB("seckill");
const col = s.order_snapshot;

function timeIt(label, fn) {
  const t0 = Date.now();
  const r = fn();
  print(label + ": " + (Date.now() - t0) + "ms" + (r !== undefined ? " -> " + r : ""));
}

timeIt("find by order_no ($in 10)", () => {
  return col.find({ order_no: { $in: [17984582701710000, 17984582701570000, 17984582701280000] } }, { order_no: 1 }).toArray().length;
});

timeIt("find by order_no 单条", () => {
  return col.find({ order_no: 17984582701710000 }).toArray().length;
});

timeIt("countDocuments 全集合", () => col.countDocuments({}));
timeIt("estimatedDocumentCount", () => col.estimatedDocumentCount());

timeIt("insertOne 空文档", () => {
  col.insertOne({ order_no: -1, probe: true });
  return "ok";
});
col.deleteOne({ order_no: -1 });

print("索引: " + JSON.stringify(col.getIndexes().map(i => i.name)));
