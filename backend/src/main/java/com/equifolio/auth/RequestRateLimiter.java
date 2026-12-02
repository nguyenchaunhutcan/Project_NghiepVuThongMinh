package com.equifolio.auth;

import jakarta.servlet.http.HttpServletRequest;
import java.net.InetAddress;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.time.Clock;
import java.util.*;

/** Per-instance, bounded fixed windows. No passwords, raw usernames or prompts are stored. */
public final class RequestRateLimiter {
    private record Window(long expiresAt, int count) {}
    private record Rule(String key, int limit, long millis) {}
    private final Map<String, Window> windows = new HashMap<>();
    private final Map<Long, Integer> activeChats = new HashMap<>();
    private final Clock clock;
    private final String proxyHost;
    private Set<String> proxyAddresses = Set.of();
    private long proxyExpires;
    private final int loginLimit, chatMinute, chatDay;
    public RequestRateLimiter(String proxyHost, int loginLimit, int chatMinute, int chatDay) {
        this(Clock.systemUTC(), proxyHost, loginLimit, chatMinute, chatDay);
    }
    RequestRateLimiter(Clock clock, String proxyHost, int loginLimit, int chatMinute, int chatDay) {
        this.clock = clock; this.proxyHost = proxyHost;
        if (loginLimit < 1 || chatMinute < 1 || chatDay < 1) throw new IllegalArgumentException("Rate limits must be positive");
        this.loginLimit = loginLimit; this.chatMinute = chatMinute; this.chatDay = chatDay;
    }
    public synchronized String clientAddress(HttpServletRequest request) {
        if (!proxyHost.isBlank() && clock.millis() >= proxyExpires) {
            try { var addresses = new HashSet<String>(); for (var ip : InetAddress.getAllByName(proxyHost)) addresses.add(ip.getHostAddress()); proxyAddresses = addresses; }
            catch (java.net.UnknownHostException ex) { proxyAddresses = Set.of(); }
            proxyExpires = clock.millis() + 30_000;
        }
        String header = request.getHeader("X-Real-IP");
        return proxyAddresses.contains(request.getRemoteAddr()) && header != null && header.matches("[0-9a-fA-F:.]{3,45}") ? header : request.getRemoteAddr();
    }
    public synchronized void login(String account, String ip) {
        String identity = hash(account.trim().toLowerCase(Locale.ROOT));
        check(List.of(new Rule("login-ip:"+hash(ip), 100, 600_000),
                new Rule("login-pair:"+identity+":"+hash(ip), loginLimit, 600_000), new Rule("login-account:"+identity, 60, 600_000)));
    }
    public synchronized void register(String ip) { check(List.of(new Rule("register:"+hash(ip), 5, 1_800_000))); }
    public synchronized void beginChat(Long userId) {
        if (activeChats.getOrDefault(userId, 0) >= 2) throw new RateLimitExceededException(2);
        check(List.of(new Rule("chat-minute:"+userId, chatMinute, 60_000), new Rule("chat-day:"+userId, chatDay, 86_400_000)));
        activeChats.merge(userId, 1, Integer::sum);
    }
    public synchronized void endChat(Long userId) {
        activeChats.computeIfPresent(userId, (key, count) -> count <= 1 ? null : count - 1);
    }
    private void check(List<Rule> rules) {
        long now = clock.millis(); windows.entrySet().removeIf(entry -> entry.getValue().expiresAt <= now);
        if (windows.size() + rules.size() > 20_000) throw new RateLimitExceededException(60);
        for (var rule : rules) {
            var window = windows.get(rule.key);
            if (window != null && window.count >= rule.limit) throw new RateLimitExceededException(Math.max(1, (window.expiresAt-now+999)/1000));
        }
        for (var rule : rules) {
            var window = windows.get(rule.key);
            windows.put(rule.key, new Window(window == null ? now + rule.millis : window.expiresAt, window == null ? 1 : window.count + 1));
        }
    }
    private static String hash(String value) {
        try { return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8))); }
        catch (NoSuchAlgorithmException impossible) { throw new IllegalStateException("SHA-256 unavailable", impossible); }
    }
}
