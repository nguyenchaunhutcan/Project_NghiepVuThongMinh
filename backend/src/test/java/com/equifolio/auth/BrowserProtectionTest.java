package com.equifolio.auth;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.MockHttpServletRequest;
import java.time.*;
import static org.junit.jupiter.api.Assertions.*;
class BrowserProtectionTest {
 @Test void publicHostUsesSecureBehindHttpProxyAndLocalhostRemainsUsable() {
  var policy = new BrowserCookiePolicy("auto", 86400000);
  var req = new MockHttpServletRequest(); req.setServerName("caotuonghung.id.vn");
  assertTrue(policy.secure(req)); assertTrue(policy.auth("test", req).toString().contains("Secure"));
  assertTrue(policy.clearCsrf(req).toString().startsWith("__Host-XSRF-TOKEN="));
  req.setServerName("localhost"); assertFalse(policy.secure(req));
  assertTrue(policy.auth("test", req).isHttpOnly()); assertEquals("Lax", policy.auth("test", req).getSameSite());
  assertEquals(0, policy.clearAuth(req).getMaxAge().getSeconds());
  req.setSecure(true); assertTrue(policy.secure(req));
 }
 @Test void throttlesNormalizedAccountAndIsolatesUsersAndReleasesChatPermit() {
  var limiter = new RequestRateLimiter("", 2, 3, 20);
  limiter.login("User", "127.0.0.1"); limiter.login(" user ", "127.0.0.1");
  assertThrows(RateLimitExceededException.class, () -> limiter.login("USER", "127.0.0.1"));
  limiter.login("other", "127.0.0.1");
  limiter.beginChat(1L); limiter.beginChat(1L);
  assertThrows(RateLimitExceededException.class, () -> limiter.beginChat(1L));
  limiter.beginChat(2L); limiter.endChat(1L); limiter.beginChat(1L); limiter.endChat(1L);
  assertThrows(RateLimitExceededException.class, () -> limiter.beginChat(1L));
 }
 @Test void neverTrustsClientProvidedProxyHeadersByDefault() {
  var req = new MockHttpServletRequest(); req.setRemoteAddr("10.1.2.3"); req.addHeader("X-Real-IP", "1.1.1.1");
  assertEquals("10.1.2.3", new RequestRateLimiter("", 8, 12, 200).clientAddress(req));
 }
 @Test void windowsExpireAndRejectWeakJwtSecrets() {
  class MutableClock extends Clock { long now; public ZoneId getZone(){return ZoneOffset.UTC;} public Clock withZone(ZoneId z){return this;} public Instant instant(){return Instant.ofEpochMilli(now);} }
  var clock = new MutableClock(); var limiter = new RequestRateLimiter(clock, "", 1, 12, 200);
  limiter.login("user", "ip"); assertThrows(RateLimitExceededException.class, () -> limiter.login("user", "ip"));
  clock.now=600001; assertDoesNotThrow(() -> limiter.login("user", "ip"));
  assertThrows(IllegalStateException.class, () -> new JwtTokenProvider("", 1000));
  assertThrows(IllegalStateException.class, () -> new JwtTokenProvider("short", 1000));
 }
}
