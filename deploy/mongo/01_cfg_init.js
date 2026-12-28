// 配置服务器副本集初始化（只需执行一次）
rs.initiate({
  _id: "cfg",
  configsvr: true,
  members: [{ _id: 0, host: "fb-mongo-config:27017" }]
});
