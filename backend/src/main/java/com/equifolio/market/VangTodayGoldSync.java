package com.equifolio.market;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.stereotype.Service;
import java.math.BigDecimal;
import java.net.URI;
import java.net.http.*;
import java.time.*;
import java.util.*;

/** Documented public aggregate feed. Attribution is kept distinct from SJC itself. */
@Service
public class VangTodayGoldSync {
    static final String SOURCE = "vang.today";
    static final Map<String, String> TYPES = Map.of("SJL1L10", "GOLD_SJC", "SJ9999", "GOLD_RING_9999");
    private final GoldPriceStore store;
    private final ObjectMapper mapper;
    private final HttpClient client = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(6)).build();
    @Value("${market-data.gold.url:https://vang.today/api/prices}")
    private String url = "https://vang.today/api/prices";
    private volatile Map<String, Object> lastResult = Map.of("status", "WAITING", "source", SOURCE);

    public VangTodayGoldSync(GoldPriceStore store, ObjectMapper mapper) {
        this.store = store;
        this.mapper = mapper;
    }

    public synchronized Map<String, Object> sync() {
        long now = Instant.now().getEpochSecond();
        Optional<Long> covered = store.coveredUntil(SOURCE);
        if (covered.isPresent() && now - covered.get() < 240) {
            return lastResult = Map.of("status", "CACHED", "source", SOURCE);
        }
        try {
            List<GoldObservation> observations = new ArrayList<>();
            boolean backfill = covered.isEmpty() || now - covered.get() >= 86400;
            for (var type : TYPES.entrySet()) {
                if (backfill) observations.addAll(parseHistory(request(type.getKey(), true), type.getKey(), Instant.ofEpochSecond(now)));
                observations.add(parseCurrent(request(type.getKey(), false), type.getKey(), Instant.ofEpochSecond(now)));
            }
            store.save(observations, now, SOURCE);
            return lastResult = Map.of("status", "SYNCED", "source", SOURCE,
                    "observations", observations.size(), "mode", backfill ? "BACKFILL_30D" : "LATEST");
        } catch (Exception ex) {
            if (ex instanceof InterruptedException) Thread.currentThread().interrupt();
            // No writes or cursor movement on incomplete, invalid or failed responses.
            return lastResult = Map.of("status", "STALE_DATABASE", "source", SOURCE,
                    "reason", "Không tải được nguồn giá vàng; giữ dữ liệu đã lưu.");
        }
    }

    public Map<String, Object> status() { return lastResult; }

    private JsonNode request(String type, boolean history) throws Exception {
        URI address = URI.create(url + (url.contains("?") ? "&" : "?") + "type=" + type + (history ? "&days=30" : ""));
        HttpRequest req = HttpRequest.newBuilder(address).timeout(Duration.ofSeconds(12))
                .header("Accept", "application/json").header("User-Agent", "VNxCapital/1.0").GET().build();
        var response = client.send(req, HttpResponse.BodyHandlers.ofString());
        if (response.statusCode() != 200) throw new IllegalStateException("Gold feed HTTP " + response.statusCode());
        return mapper.readTree(response.body());
    }

    static GoldObservation parseCurrent(JsonNode root, String type, Instant now) {
        requireSuccess(root, type);
        if (!root.path("timestamp").canConvertToLong()) throw new IllegalArgumentException("Missing feed timestamp");
        Instant observed = Instant.ofEpochSecond(root.path("timestamp").asLong());
        if (observed.isAfter(now.plusSeconds(300)) || observed.isBefore(now.minus(Duration.ofDays(7)))) {
            throw new IllegalArgumentException("Invalid/stale feed timestamp");
        }
        if (!LocalDate.parse(root.path("date").asText()).equals(observed.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate())) {
            throw new IllegalArgumentException("Feed date mismatch");
        }
        return quote(root, type, observed);
    }

    static List<GoldObservation> parseHistory(JsonNode root, String type, Instant now) {
        requireSuccess(root, type);
        if (!root.path("history").isArray() || root.path("history").isEmpty()) throw new IllegalArgumentException("Missing history");
        LocalDate today = now.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
        List<GoldObservation> result = new ArrayList<>();
        Set<LocalDate> seen = new HashSet<>();
        for (JsonNode day : root.path("history")) {
            LocalDate date = LocalDate.parse(day.path("date").asText());
            if (date.isAfter(today) || date.isBefore(today.minusDays(30)) || !seen.add(date)) {
                throw new IllegalArgumentException("Invalid history dates");
            }
            // Daily history has no intraday quote timestamp. Midnight sorts before the current quote.
            result.add(quote(day.path("prices").path(type), type, date.atStartOfDay(ZoneId.of("Asia/Ho_Chi_Minh")).toInstant()));
        }
        return result;
    }

    private static void requireSuccess(JsonNode root, String type) {
        if (!TYPES.containsKey(type) || !root.path("success").asBoolean(false) || !type.equals(root.path("type").asText())) {
            throw new IllegalArgumentException("Invalid feed type/status");
        }
    }

    private static GoldObservation quote(JsonNode row, String type, Instant observed) {
        if (!row.path("buy").isNumber() || !row.path("sell").isNumber()) throw new IllegalArgumentException("Missing quote");
        // Feed documents VND/lượng; all application gold values use VND/chỉ (1 lượng = 10 chỉ).
        BigDecimal buy = row.path("buy").decimalValue().movePointLeft(1);
        BigDecimal sell = row.path("sell").decimalValue().movePointLeft(1);
        if (buy.signum() <= 0 || sell.compareTo(buy) < 0) throw new IllegalArgumentException("Invalid gold spread");
        return new GoldObservation(TYPES.get(type), buy, sell, observed);
    }
}
