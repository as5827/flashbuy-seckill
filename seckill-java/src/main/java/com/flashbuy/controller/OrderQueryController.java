package com.flashbuy.controller;

import com.flashbuy.common.ApiResult;
import com.flashbuy.common.ResultCode;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * 订单查询（M3 的读侧）。
 *
 * 当前只查 MySQL；等 B 交付 MongoDB 的 order_snapshot 集合后，
 * 这里要改成 CompletableFuture 并行查 Mongo 并加 300ms 超时降级（见 A-5 提示词）。
 */
@RestController
@RequestMapping("/api/order")
public class OrderQueryController {

    private final JdbcTemplate jdbc;

    public OrderQueryController(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @GetMapping("/{orderNo}")
    public ApiResult<Map<String, Object>> detail(@PathVariable long orderNo) {
        List<Map<String, Object>> rows = jdbc.queryForList(
                "SELECT order_no, user_id, activity_id, quantity, amount, status, payment_type, installments, create_time "
                        + "FROM orders WHERE order_no = ?", orderNo);
        if (rows.isEmpty()) {
            return ApiResult.fail(ResultCode.ORDER_NOT_FOUND);
        }
        List<Map<String, Object>> items = jdbc.queryForList(
                "SELECT item_seq, sku_id, category, price, quantity, freight_value, seller_id "
                        + "FROM order_item WHERE order_no = ? ORDER BY item_seq", orderNo);

        Map<String, Object> result = new LinkedHashMap<>();
        result.putAll(rows.get(0));
        result.put("items", items);
        result.put("snapshotAvailable", false);
        return ApiResult.ok(result);
    }
}
