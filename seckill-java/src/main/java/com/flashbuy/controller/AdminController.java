package com.flashbuy.controller;

import com.flashbuy.common.ApiResult;
import com.flashbuy.service.AdminService;
import com.flashbuy.service.DegradeSwitch;
import com.flashbuy.service.HealthService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 运维接口：健康检查、库存预热、现场重置、降级开关、状态汇总。
 * 演示与压测脚本大量依赖这些接口，因此全部无鉴权（课程演示环境）。
 */
@RestController
@RequestMapping("/api/admin")
public class AdminController {

    private final HealthService healthService;
    private final AdminService adminService;
    private final DegradeSwitch degradeSwitch;

    public AdminController(HealthService healthService, AdminService adminService, DegradeSwitch degradeSwitch) {
        this.healthService = healthService;
        this.adminService = adminService;
        this.degradeSwitch = degradeSwitch;
    }

    /** 各存储健康状态；任一不可用只标 DOWN，不抛 500 */
    @GetMapping("/health")
    public Map<String, String> health() {
        return healthService.check();
    }

    /** 预热活动库存到 Redis */
    @PostMapping("/warmup")
    public ApiResult<Map<String, Object>> warmUp(@RequestParam long activityId) {
        return ApiResult.ok(adminService.warmUp(activityId));
    }

    /** 重置现场：清 Redis key，dropOrders=true 时同时清掉本场已落库订单 */
    @PostMapping("/reset")
    public ApiResult<Map<String, Object>> reset(@RequestParam long activityId,
                                                @RequestParam(defaultValue = "true") boolean dropOrders) {
        return ApiResult.ok(adminService.reset(activityId, dropOrders));
    }

    /** 状态汇总：预置库存 / Redis 剩余 / MySQL 已落库 / 一致性差值 */
    @GetMapping("/stats")
    public ApiResult<Map<String, Object>> stats(@RequestParam long activityId) {
        return ApiResult.ok(adminService.stats(activityId));
    }

    /** 降级开关：redis_down / mongo_down / kafka_down / none */
    @PostMapping("/degrade")
    public ApiResult<Map<String, Object>> degrade(@RequestParam String mode) {
        DegradeSwitch.Mode target = switch (mode.toLowerCase()) {
            case "redis_down" -> DegradeSwitch.Mode.REDIS_DOWN;
            case "mongo_down" -> DegradeSwitch.Mode.MONGO_DOWN;
            case "kafka_down" -> DegradeSwitch.Mode.KAFKA_DOWN;
            default -> DegradeSwitch.Mode.NONE;
        };
        degradeSwitch.switchTo(target);
        return ApiResult.ok(Map.of("mode", degradeSwitch.current().name(),
                "switchedAt", degradeSwitch.switchedAt()));
    }

    @GetMapping("/degrade")
    public ApiResult<Map<String, Object>> degradeStatus() {
        return ApiResult.ok(Map.of("mode", degradeSwitch.current().name(),
                "switchedAt", degradeSwitch.switchedAt()));
    }
}
