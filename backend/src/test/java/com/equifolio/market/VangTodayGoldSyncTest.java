package com.equifolio.market;

import com.fasterxml.jackson.databind.*;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import java.math.BigDecimal;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;

class VangTodayGoldSyncTest {
    final ObjectMapper mapper = new ObjectMapper();

    @Test void recordedPublicPayloadsHaveCorrectTickersUnitsAndDates() throws Exception {
        Instant now = Instant.parse("2026-10-23T14:00:00Z");
        var sjc = VangTodayGoldSync.parseHistory(fixture("vangtoday-sjc-history.json"), "SJL1L10", now);
        var ring = VangTodayGoldSync.parseHistory(fixture("vangtoday-ring-history.json"), "SJ9999", now);
        assertEquals(30, sjc.size()); assertEquals(30, ring.size());
        assertEquals("GOLD_SJC", sjc.getFirst().ticker());
        assertEquals("GOLD_RING_9999", ring.getFirst().ticker());
        assertEquals(0, sjc.getFirst().sell().compareTo(new BigDecimal("14200000")));
        assertEquals(0, ring.getFirst().sell().compareTo(new BigDecimal("13900000")));
        var current = VangTodayGoldSync.parseCurrent(fixture("vangtoday-current.json"), "SJL1L10", now);
        assertEquals(LocalDate.of(2026, 10, 23), current.date());
        assertTrue(current.observedAt().isAfter(sjc.getFirst().observedAt()));
    }

    @Test void rejectsMalformedQuotesFutureDatesAndMixedSeries() throws Exception {
        var valid = (com.fasterxml.jackson.databind.node.ObjectNode) fixture("vangtoday-current.json");
        Instant now = Instant.parse("2026-10-23T14:00:00Z");
        assertThrows(IllegalArgumentException.class, () -> VangTodayGoldSync.parseCurrent(valid, "SJ9999", now));
        var negative = valid.deepCopy(); negative.put("buy", -1);
        assertThrows(IllegalArgumentException.class, () -> VangTodayGoldSync.parseCurrent(negative, "SJL1L10", now));
        var crossed = valid.deepCopy(); crossed.put("sell", 1);
        assertThrows(IllegalArgumentException.class, () -> VangTodayGoldSync.parseCurrent(crossed, "SJL1L10", now));
        var future = valid.deepCopy(); future.put("timestamp", now.plusSeconds(1000).getEpochSecond());
        assertThrows(IllegalArgumentException.class, () -> VangTodayGoldSync.parseCurrent(future, "SJL1L10", now));
        var missing = valid.deepCopy(); missing.remove("timestamp");
        assertThrows(IllegalArgumentException.class, () -> VangTodayGoldSync.parseCurrent(missing, "SJL1L10", now));
    }

    @Test void backfillAndLatestAreSavedAtomicallyWithSourceThenRefreshOnlyLatest() throws Exception {
        var store = mock(GoldPriceStore.class);
        var count = new AtomicInteger();
        var broken = new java.util.concurrent.atomic.AtomicBoolean();
        var server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        server.createContext("/prices", exchange -> {
            count.incrementAndGet();
            String query = exchange.getRequestURI().getQuery();
            String type = query.contains("SJ9999") ? "SJ9999" : "SJL1L10";
            String today = LocalDate.now(ZoneId.of("Asia/Ho_Chi_Minh")).toString();
            String payload = query.contains("days=")
                    ? "{\"success\":true,\"type\":\"%s\",\"history\":[{\"date\":\"%s\",\"prices\":{\"%s\":{\"buy\":139000000,\"sell\":142000000}}}]}".formatted(type, today, type)
                    : "{\"success\":true,\"type\":\"%s\",\"date\":\"%s\",\"timestamp\":%d,\"buy\":139000000,\"sell\":142000000}".formatted(type, today, Instant.now().getEpochSecond());
            byte[] body = payload.getBytes(StandardCharsets.UTF_8);
            exchange.sendResponseHeaders(broken.get() ? 503 : 200, body.length);
            exchange.getResponseBody().write(body); exchange.close();
        });
        server.start();
        try {
            var sync = new VangTodayGoldSync(store, mapper);
            ReflectionTestUtils.setField(sync, "url", "http://127.0.0.1:" + server.getAddress().getPort() + "/prices");
            when(store.coveredUntil("vang.today")).thenReturn(Optional.empty());
            assertEquals("BACKFILL_30D", sync.sync().get("mode"));
            assertEquals(4, count.get());
            verify(store).save(argThat(rows -> rows.size() == 4 && rows.stream().allMatch(r -> r.sell().compareTo(new BigDecimal("14200000")) == 0)), anyLong(), eq("vang.today"));
            clearInvocations(store);
            when(store.coveredUntil("vang.today")).thenReturn(Optional.of(Instant.now().getEpochSecond()));
            assertEquals("CACHED", sync.sync().get("status"));
            assertEquals(4, count.get());
            when(store.coveredUntil("vang.today")).thenReturn(Optional.of(Instant.now().minusSeconds(301).getEpochSecond()));
            assertEquals("LATEST", sync.sync().get("mode"));
            assertEquals(6, count.get());
            clearInvocations(store); broken.set(true);
            assertEquals("STALE_DATABASE", sync.sync().get("status"));
            verify(store, never()).save(anyList(), anyLong(), anyString());
            verify(store, never()).save(anyList(), anyLong());
        } finally { server.stop(0); }
    }

    @Test void defaultRouterUsesNewFeedAndDoesNotNeedLegacyApiKey() {
        var store = mock(GoldPriceStore.class);
        var feed = mock(VangTodayGoldSync.class);
        var result = Map.<String, Object>of("status", "SYNCED", "source", "vang.today");
        when(feed.sync()).thenReturn(result);
        assertSame(result, new GoldHistorySync(store, mapper, feed).sync());
        verifyNoInteractions(store);
    }

    private JsonNode fixture(String name) throws Exception {
        try (var input = getClass().getResourceAsStream("/gold/" + name)) {
            return mapper.readTree(Objects.requireNonNull(input));
        }
    }
}
