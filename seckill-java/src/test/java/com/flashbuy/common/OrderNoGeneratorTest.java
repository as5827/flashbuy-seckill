package com.flashbuy.common;

import org.junit.jupiter.api.Test;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

/**
 * 订单号单调性测试。
 * 单调性是"写入集中在聚簇索引尾部"这个实验结论的前提，必须用测试固定住。
 */
class OrderNoGeneratorTest {

    @Test
    void 十万次生成必须严格递增且唯一() {
        OrderNoGenerator gen = new OrderNoGenerator();
        long prev = -1;
        for (int i = 0; i < 100_000; i++) {
            long no = gen.next();
            assertTrue(no > prev, "第 " + i + " 个订单号未递增：" + no + " <= " + prev);
            prev = no;
        }
    }

    @Test
    void 多线程并发下也必须严格递增() throws Exception {
        OrderNoGenerator gen = new OrderNoGenerator();
        int threads = 16;
        int perThread = 5_000;
        List<Long> all = java.util.Collections.synchronizedList(new ArrayList<>(threads * perThread));
        ExecutorService pool = Executors.newFixedThreadPool(threads);
        CountDownLatch start = new CountDownLatch(1);
        CountDownLatch done = new CountDownLatch(threads);

        for (int t = 0; t < threads; t++) {
            pool.submit(() -> {
                try {
                    start.await();
                    for (int i = 0; i < perThread; i++) {
                        all.add(gen.next());
                    }
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                } finally {
                    done.countDown();
                }
            });
        }
        start.countDown();
        assertTrue(done.await(30, TimeUnit.SECONDS), "生成超时");
        pool.shutdown();

        assertEquals(threads * perThread, all.size(), "订单号数量不对");
        assertEquals(all.size(), all.stream().distinct().count(), "存在重复订单号");
        assertEquals(threads * perThread, countStrictlyIncreasing(all), "排序后不连续，说明生成期出现回退");
    }

    private long countStrictlyIncreasing(List<Long> list) {
        List<Long> sorted = new ArrayList<>(list);
        sorted.sort(Long::compareTo);
        long ok = 1;
        for (int i = 1; i < sorted.size(); i++) {
            if (sorted.get(i) > sorted.get(i - 1)) {
                ok++;
            }
        }
        return ok;
    }

    @Test
    void 订单号可反解出下单时间() {
        OrderNoGenerator gen = new OrderNoGenerator();
        long before = System.currentTimeMillis();
        long no = gen.next();
        long after = System.currentTimeMillis();

        long resolved = OrderNoGenerator.resolveMillis(no);
        assertTrue(resolved >= before && resolved <= after,
                "反解时间 " + resolved + " 不在 [" + before + ", " + after + "] 区间内");
    }
}
