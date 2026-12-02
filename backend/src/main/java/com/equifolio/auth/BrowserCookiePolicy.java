package com.equifolio.auth;

import jakarta.servlet.http.HttpServletRequest;
import java.time.Duration;
import java.util.Locale;
import java.util.Set;
import org.springframework.http.ResponseCookie;

/** AUTO permits plain HTTP only for explicit loopback hostnames; public hosts always use Secure. */
public final class BrowserCookiePolicy {
    private final String mode;
    private final Duration tokenAge;
    public BrowserCookiePolicy(String mode, long expirationMs) {
        this.mode = mode.toLowerCase(Locale.ROOT);
        if (!Set.of("auto", "true", "false").contains(this.mode)) throw new IllegalArgumentException("AUTH_COOKIE_SECURE must be auto, true or false");
        this.tokenAge = Duration.ofMillis(expirationMs);
    }
    public boolean secure(HttpServletRequest request) {
        if (!mode.equals("auto")) return Boolean.parseBoolean(mode);
        return request.isSecure() || !Set.of("localhost", "127.0.0.1", "::1", "[::1]").contains(request.getServerName().toLowerCase(Locale.ROOT));
    }
    public String csrfCookieName(HttpServletRequest request) { return secure(request) ? "__Host-XSRF-TOKEN" : "XSRF-TOKEN"; }
    public ResponseCookie auth(String token, HttpServletRequest request) { return cookie("access_token", token, request, tokenAge); }
    public ResponseCookie clearAuth(HttpServletRequest request) { return cookie("access_token", "", request, Duration.ZERO); }
    public ResponseCookie clearCsrf(HttpServletRequest request) { return cookie(csrfCookieName(request), "", request, Duration.ZERO); }
    private ResponseCookie cookie(String name, String value, HttpServletRequest request, Duration age) {
        return ResponseCookie.from(name, value).httpOnly(true).secure(secure(request)).path("/").sameSite("Lax").maxAge(age).build();
    }
}
