package com.flashbuy.service;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.kafka.core.KafkaTemplate;
import org.springframework.stereotype.Service;

import java.util.LinkedHashMap;
import java.util.Map;

/**
 * 中间件健康探测。
 * 每个依赖独立 try-catch：任一不可用只标 DOWN，不影响接口返回 200，
 * 否则压测/演练时整个健康检查会变成 500，反而掩盖真实状态。
 */
@Service
public class HealthService {

    private static final Logger log = LoggerFactory.getLogger(HealthService.class);

    private final JdbcTemplate jdbc;
    private final StringRedisTemplate redis;
    private final KafkaTemplate<String, String> kafka;

    public HealthService(JdbcTemplate jdbc, StringRedisTemplate redis, KafkaTemplate<String, String> kafka) {
        this.jdbc = jdbc;
        this.redis = redis;
        this.kafka = kafka;
    }

    public Map<String, String> check() {
        Map<String, String> result = new LinkedHashMap<>();
        result.put("mysql", probe(() -> jdbc.queryForObject("SELECT 1", Integer.class) != null));
        result.put("redis", probe(() -> {
            String pong = redis.getConnectionFactory().getConnection().ping();
            return "PONG".equalsIgnoreCase(pong);
        }));
        result.put("kafka", probe(() -> {
            kafka.partitionsFor("seckill-order");
            return true;
        }));
        return result;
    }

    private String probe(Probe p) {
        try {
            return p.run() ? "UP" : "DOWN";
        } catch (Exception e) {
            log.debug("健康探测失败：{}", e.getMessage());
            return "DOWN";
        }
    }

    @FunctionalInterface
    private interface Probe {
        boolean run() throws Exception;
    }
}
