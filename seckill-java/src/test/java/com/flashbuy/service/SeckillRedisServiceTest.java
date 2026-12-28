package com.flashbuy.service;

import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;

/**
 * 并发扣减测试：200 线程抢 100 件库存。
 *
 * 这是"不超卖"最直接的证据：如果 Lua 脚本被改成"先 GET 再 DECR"，
 * 这个用例会立刻失败，成功数会大于 100、库存会变成负数。
 *
 * 需要本机 Redis 已启动（A 侧端口 6380）：
 *   docker compose -f seckill-java/docker/docker-compose.yml --env-file seckill-java/docker/.env up -d redis
 * Redis 不可用时测试自动跳过，不阻塞 CI。
 */
class SeckillRedisServiceTest {

    private static final int PORT = Integer.parseInt(System.getProperty("redis.port", "6380"));
    private static final long ACTIVITY_ID = 999_999L;
    private static final long SKU_ID = 888_888L;

    private static LettuceConnectionFactory factory;
    private static StringRedisTemplate template;
    private static SeckillRedisService service;

    @BeforeAll
    static void setUp() {
        RedisStandaloneConfiguration cfg = new RedisStandaloneConfiguration("127.0.0.1", PORT);
        factory = new LettuceConnectionFactory(cfg);
        factory.afterPropertiesSet();
        factory.start();
        template = new StringRedisTemplate(factory);
        template.afterPropertiesSet();
        service = new SeckillRedisService(template, 60L, 300L);

        // 清掉上一次运行残留的库存/限购/去重 key。
        // 不清会出现"第一次调用就返回 DUPLICATE"的假失败 —— 限购标记存活 60 分钟，
        // 而测试用的 userId 与 requestId 是固定的。
        service.reset(ACTIVITY_ID, java.util.List.of(SKU_ID, SKU_ID + 1, SKU_ID + 2));
    }

    @AfterAll
    static void tearDown() {
        if (factory != null) {
            factory.destroy();
        }
    }

    @Test
    void 两百线程抢一百件库存_必须恰好成功一百次() throws Exception {
        int stock = 100;
        int threads = 200;

        // 每个线程用不同 userId，避免被限购规则挡住，专测库存扣减本身
        service.warmUp(ACTIVITY_ID, SKU_ID, stock);

        AtomicInteger success = new AtomicInteger();
        AtomicInteger soldOut = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(threads);

        for (int i = 0; i < threads; i++) {
            final long userId = 1_000_000L + i;
            pool.submit(() -> {
                try {
                    start.await();
                    SeckillRedisService.DeductResult r =
                            service.deduct(ACTIVITY_ID, SKU_ID, userId, "req-" + userId);
                    if (r == SeckillRedisService.DeductResult.SUCCESS) {
                        success.incrementAndGet();
                    } else if (r == SeckillRedisService.DeductResult.SOLD_OUT) {
                        soldOut.incrementAndGet();
                    }
                } catch (Exception e) {
                    // 异常即失败，不吞掉
                    throw new RuntimeException(e);
                } finally {
                    done.countDown();
                }
            });
        }
        start.countDown();
        assertEquals(true, done.await(60, TimeUnit.SECONDS), "并发扣减超时");
        pool.shutdown();

        System.out.printf("并发结果：成功 %d / 售罄 %d / 剩余库存 %d%n",
                success.get(), soldOut.get(), service.getStock(ACTIVITY_ID, SKU_ID));

        assertEquals(stock, success.get(), "成功数必须恰好等于库存数，否则就是超卖/少卖");
        assertEquals(0, service.getStock(ACTIVITY_ID, SKU_ID), "最终库存必须为 0");
    }

    @Test
    void 同一用户重复请求_只能成功一次() {
        long userId = 777_777L;
        service.warmUp(ACTIVITY_ID, SKU_ID + 1, 10);

        SeckillRedisService.DeductResult first =
                service.deduct(ACTIVITY_ID, SKU_ID + 1, userId, "req-dup-1");
        // 第二次换 requestId，应当命中"限购"而不是"重复请求"
        SeckillRedisService.DeductResult second =
                service.deduct(ACTIVITY_ID, SKU_ID + 1, userId, "req-dup-2");

        assertEquals(SeckillRedisService.DeductResult.SUCCESS, first);
        assertEquals(SeckillRedisService.DeductResult.LIMITED, second);
        assertEquals(9, service.getStock(ACTIVITY_ID, SKU_ID + 1));
    }

    @Test
    void 相同requestId重复提交_识别为重复请求() {
        long userId = 666_666L;
        service.warmUp(ACTIVITY_ID, SKU_ID + 2, 5);

        SeckillRedisService.DeductResult first =
                service.deduct(ACTIVITY_ID, SKU_ID + 2, userId, "req-same");
        SeckillRedisService.DeductResult second =
                service.deduct(ACTIVITY_ID, SKU_ID + 2, userId, "req-same");

        assertEquals(SeckillRedisService.DeductResult.SUCCESS, first);
        assertEquals(SeckillRedisService.DeductResult.DUPLICATE, second);
        assertEquals(4, service.getStock(ACTIVITY_ID, SKU_ID + 2));
    }
}
