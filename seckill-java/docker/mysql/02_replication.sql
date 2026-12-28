-- 主库初始化：创建复制账号，供从库半同步复制使用
-- 说明：本文件只在数据目录为空时执行一次（docker-entrypoint-initdb.d 机制）
CREATE USER IF NOT EXISTS 'repl'@'%' IDENTIFIED WITH mysql_native_password BY 'repl123456';
GRANT REPLICATION SLAVE, REPLICATION CLIENT ON *.* TO 'repl'@'%';

-- 半同步插件（MySQL 8.0 内置，安装后可开 E4 的"半同步退化为异步"实验）
INSTALL PLUGIN rpl_semi_sync_master SONAME 'semisync_master.so';
SET GLOBAL rpl_semi_sync_master_enabled = ON;
SET GLOBAL rpl_semi_sync_master_timeout = 3000;

FLUSH PRIVILEGES;
