// 分片 1 副本集初始化（只需执行一次）
rs.initiate({
  _id: "sh1",
  members: [{ _id: 0, host: "fb-mongo-shard1:27017" }]
});
