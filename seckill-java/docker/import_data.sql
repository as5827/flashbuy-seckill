-- =====================================================================
-- 【A 侧】把 980 万条生成数据导入 MySQL（服务端 LOAD DATA INFILE）
-- 前置：compose 已把生成数据目录只读挂载到容器 /data
-- 执行：docker exec -i fb-mysql-master mysql -uroot -p<pwd> < import_data.sql
--
-- 为什么用 INFILE 而不是 LOCAL INFILE：
--   LOCAL 走客户端→服务端逐包传输，373 万行明细要几分钟；
--   INFILE 由 mysqld 直接读本地文件，同样数据通常 30 秒内完成。
-- =====================================================================
USE seckill;

SET SESSION unique_checks = 0;
SET SESSION foreign_key_checks = 0;
-- 注意：不关闭 binlog。关闭虽能提速，但会让后续主从复制缺少这批数据，
-- 后面配主从时还得重新 dump 一次，得不偿失。

-- 1) 商品 20 万
LOAD DATA INFILE '/data/product.csv' INTO TABLE product
  CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (sku_id, title, category, price, weight_g, seller_id);

-- 2) 用户 50 万
LOAD DATA INFILE '/data/customer.csv' INTO TABLE customer
  CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (user_id, state, register_time);

-- 3) 秒杀活动 500 场
LOAD DATA INFILE '/data/seckill_activity.csv' INTO TABLE seckill_activity
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (activity_id, start_ts, end_ts);

-- 4) 活动商品 1 万行
LOAD DATA INFILE '/data/seckill_item.csv' INTO TABLE seckill_item
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (activity_id, sku_id, stock);

-- 5) 订单 193 万（order_no 为单调主键，聚簇索引尾部插入）
LOAD DATA INFILE '/data/orders.csv' INTO TABLE orders
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (order_no, user_id, activity_id, quantity, amount, status, payment_type, installments, create_time);

-- 6) 订单明细 373 万
LOAD DATA INFILE '/data/order_item.csv' INTO TABLE order_item
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (order_no, item_seq, sku_id, category, price, quantity, freight_value, seller_id);

SET SESSION unique_checks = 1;
SET SESSION foreign_key_checks = 1;

-- 导入结果复核
SELECT 'product' AS tbl, COUNT(*) AS rows_cnt FROM product
UNION ALL SELECT 'customer', COUNT(*) FROM customer
UNION ALL SELECT 'seckill_activity', COUNT(*) FROM seckill_activity
UNION ALL SELECT 'seckill_item', COUNT(*) FROM seckill_item
UNION ALL SELECT 'orders', COUNT(*) FROM orders
UNION ALL SELECT 'order_item', COUNT(*) FROM order_item;
