-- 重新导入 4 张维度表（CSV 已归一化为 LF 换行）
-- 先清空再导入：这批数据此前因 CSV 为 CRLF 导致 seller_id 尾部带 0x0D
USE seckill;

TRUNCATE TABLE product;
TRUNCATE TABLE customer;
TRUNCATE TABLE seckill_activity;
TRUNCATE TABLE seckill_item;

LOAD DATA INFILE '/data/product.csv' INTO TABLE product
  CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (sku_id, title, category, price, weight_g, seller_id);

LOAD DATA INFILE '/data/customer.csv' INTO TABLE customer
  CHARACTER SET utf8mb4
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (user_id, state, register_time);

LOAD DATA INFILE '/data/seckill_activity.csv' INTO TABLE seckill_activity
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (activity_id, start_ts, end_ts);

LOAD DATA INFILE '/data/seckill_item.csv' INTO TABLE seckill_item
  FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '"'
  LINES TERMINATED BY '\n' IGNORE 1 LINES
  (activity_id, sku_id, stock);

SELECT 'product' AS tbl, COUNT(*) AS cnt FROM product
UNION ALL SELECT 'customer', COUNT(*) FROM customer
UNION ALL SELECT 'seckill_activity', COUNT(*) FROM seckill_activity
UNION ALL SELECT 'seckill_item', COUNT(*) FROM seckill_item;
