// 分片 2 副本集初始化（只需执行一次）
rs.initiate({
  _id: "sh2",
  members: [{ _id: 0, host: "fb-mongo-shard2:27017" }]
});
