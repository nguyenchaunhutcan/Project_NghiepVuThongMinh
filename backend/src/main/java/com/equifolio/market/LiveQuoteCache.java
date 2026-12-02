package com.equifolio.market;

import com.equifolio.auth.RateLimitExceededException;
import java.time.Clock;
import java.util.*;
import java.util.concurrent.*;
import java.util.function.Function;

/** Bounded cache; coalesces same-symbol requests without holding a global network lock. */
final class LiveQuoteCache {
    private record Quote(Map<String, Object> value, long expires) {}
    private final Map<String, Quote> cache = new HashMap<>();
    private final Map<String, CompletableFuture<Map<String, Object>>> pending = new HashMap<>();
    private final Clock clock;
    LiveQuoteCache() { this(Clock.systemUTC()); }
    LiveQuoteCache(Clock clock) { this.clock = clock; }
    Map<String, Object> get(String ticker, Function<String, Map<String, Object>> loader) {
        String symbol = ticker == null ? "" : ticker.trim().toUpperCase(Locale.ROOT);
        if (!symbol.matches("[A-Z0-9]{1,12}")) throw new IllegalArgumentException("Mã tài sản không hợp lệ");
        CompletableFuture<Map<String, Object>> future;
        boolean owner = false;
        synchronized (this) {
            long now = clock.millis();
            cache.entrySet().removeIf(e -> e.getValue().expires <= now);
            Quote hit = cache.get(symbol);
            if (hit != null) return hit.value;
            future = pending.get(symbol);
            if (future == null) {
                if (pending.size() >= 4) throw new RateLimitExceededException(2);
                future = new CompletableFuture<>(); pending.put(symbol, future); owner = true;
            }
        }
        if (!owner) {
            try { return future.get(7, TimeUnit.SECONDS); }
            catch (InterruptedException e) { Thread.currentThread().interrupt(); throw new RateLimitExceededException(2); }
            catch (ExecutionException | TimeoutException e) { throw new RateLimitExceededException(2); }
        }
        try {
            Map<String, Object> value = Map.copyOf(loader.apply(symbol));
            synchronized (this) {
                if (cache.size() >= 256) cache.remove(cache.keySet().iterator().next());
                cache.put(symbol, new Quote(value, clock.millis() + (value.isEmpty() ? 5_000 : 30_000)));
            }
            future.complete(value); return value;
        } catch (RuntimeException | Error error) {
            future.completeExceptionally(error); throw error;
        } finally { synchronized (this) { pending.remove(symbol); } }
    }
}
