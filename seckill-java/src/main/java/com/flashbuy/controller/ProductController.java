package com.flashbuy.controller;

import com.flashbuy.common.ApiResult;
import com.flashbuy.service.ProductSearchService;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

import java.util.Map;

/**
 * 商品检索（M2）：关键词 + 类目 + 价格区间。
 * 走 Redis 缓存 -> Elasticsearch 倒排索引，不查 MySQL 全表。
 */
@RestController
@RequestMapping("/api/product")
public class ProductController {

    private final ProductSearchService searchService;

    public ProductController(ProductSearchService searchService) {
        this.searchService = searchService;
    }

    @GetMapping("/search")
    public ApiResult<Map<String, Object>> search(
            @RequestParam(required = false) String keyword,
            @RequestParam(required = false) String category,
            @RequestParam(required = false) Double minPrice,
            @RequestParam(required = false) Double maxPrice,
            @RequestParam(defaultValue = "1") int page,
            @RequestParam(defaultValue = "10") int size) {
        return ApiResult.ok(searchService.search(keyword, category, minPrice, maxPrice, page, Math.min(size, 50)));
    }
}
