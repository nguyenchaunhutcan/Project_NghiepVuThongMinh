package com.equifolio.auth;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import org.springframework.security.web.csrf.*;

/** HttpOnly cookie + masked token delivered by the same-origin JSON endpoint. */
public final class BrowserCsrfRepository implements CsrfTokenRepository {
    private final BrowserCookiePolicy policy;
    private final CookieCsrfTokenRepository local = repository(false);
    private final CookieCsrfTokenRepository secure = repository(true);
    public BrowserCsrfRepository(BrowserCookiePolicy policy) { this.policy = policy; }
    private static CookieCsrfTokenRepository repository(boolean secure) {
        var repository = new CookieCsrfTokenRepository();
        repository.setCookieName(secure ? "__Host-XSRF-TOKEN" : "XSRF-TOKEN");
        repository.setCookiePath("/");
        repository.setCookieCustomizer(cookie -> cookie.secure(secure).httpOnly(true).sameSite("Lax"));
        return repository;
    }
    private CookieCsrfTokenRepository repository(HttpServletRequest request) { return policy.secure(request) ? secure : local; }
    public CsrfToken generateToken(HttpServletRequest request) { return repository(request).generateToken(request); }
    public void saveToken(CsrfToken token, HttpServletRequest request, HttpServletResponse response) { repository(request).saveToken(token, request, response); }
    public CsrfToken loadToken(HttpServletRequest request) { return repository(request).loadToken(request); }
}
