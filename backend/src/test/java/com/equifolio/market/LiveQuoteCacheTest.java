package com.equifolio.market;

import com.equifolio.auth.RateLimitExceededException;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class LiveQuoteCacheTest {
    static class MutableClock extends Clock {
        long millis;
        public ZoneId getZone() { return ZoneOffset.UTC; }
        public Clock withZone(ZoneId zone) { return this; }
        public Instant instant() { return Instant.ofEpochMilli(millis); }
    }
    @Test void normalizesCachesExpiresAndRejectsUrlInjectionBeforeLoading() {
        var clock = new MutableClock(); var cache = new LiveQuoteCache(clock); var calls = new AtomicInteger();
        java.util.function.Function<String,Map<String,Object>> load = ticker -> { calls.incrementAndGet(); return Map.of("price",100,"ticker",ticker); };
        assertEquals("FPT", cache.get(" fpt ",load).get("ticker"));
        cache.get("FPT",load); assertEquals(1,calls.get());
        clock.millis=30_001; cache.get("FPT",load); assertEquals(2,calls.get());
        for (String invalid : List.of("FPT&from=0","../x","https://x","A".repeat(13),""))
            assertThrows(IllegalArgumentException.class, () -> cache.get(invalid,load));
        assertEquals(2,calls.get());
        assertThrows(UnsupportedOperationException.class, () -> cache.get("FPT",load).put("price",1));
    }
    @Test void cachesFailuresBriefly() {
        var clock=new MutableClock(); var cache=new LiveQuoteCache(clock); var calls=new AtomicInteger();
        java.util.function.Function<String,Map<String,Object>> load=ticker->{calls.incrementAndGet();return Map.of();};
        cache.get("BAD",load); cache.get("BAD",load); assertEquals(1,calls.get());
        clock.millis=5001; cache.get("BAD",load); assertEquals(2,calls.get());
    }
    @Test void capsConcurrentUpstreamsAndCoalescesSameSymbol() throws Exception {
        var cache=new LiveQuoteCache(); var entered=new CountDownLatch(4); var release=new CountDownLatch(1); var calls=new AtomicInteger();
        var pool=Executors.newFixedThreadPool(6);
        java.util.function.Function<String,Map<String,Object>> load=ticker->{
            calls.incrementAndGet(); entered.countDown();
            try { if(!release.await(3,TimeUnit.SECONDS)) throw new IllegalStateException("timeout"); }
            catch(InterruptedException e){Thread.currentThread().interrupt();throw new IllegalStateException(e);}
            return Map.of("ticker",ticker);
        };
        try {
            var futures=new ArrayList<Future<Map<String,Object>>>();
            for(String ticker:List.of("FPT","HPG","VCB","SSI")) futures.add(pool.submit(()->cache.get(ticker,load)));
            assertTrue(entered.await(2,TimeUnit.SECONDS));
            var same=pool.submit(()->cache.get("FPT",load));
            assertThrows(RateLimitExceededException.class,()->cache.get("VNM",load));
            release.countDown();
            for(var future:futures) assertFalse(future.get(2,TimeUnit.SECONDS).isEmpty());
            assertEquals("FPT",same.get(2,TimeUnit.SECONDS).get("ticker")); assertEquals(4,calls.get());
        } finally { release.countDown(); pool.shutdownNow(); }
    }
}
