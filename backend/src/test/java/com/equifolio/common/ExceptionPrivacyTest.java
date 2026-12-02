package com.equifolio.common;
import com.equifolio.auth.RateLimitExceededException;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class ExceptionPrivacyTest {
 @Test void unexpectedErrorsNeverExposeExceptionMessage() {
  var response=new GlobalExceptionHandler().handleGeneralException(new RuntimeException("SQL secret-password /private/path"));
  assertEquals(500,response.getStatusCode().value());
  assertNotNull(response.getHeaders().getFirst("X-Error-Id"));
  assertFalse(response.getBody().getMessage().contains("secret-password"));
  assertFalse(response.getBody().getMessage().contains("/private/path"));
 }
 @Test void serverStatusExceptionsAndConflictMessagesAreSanitized() {
  var handler=new GlobalExceptionHandler();
  var response=handler.handleResponseStatus(new org.springframework.web.server.ResponseStatusException(org.springframework.http.HttpStatus.BAD_GATEWAY,"upstream-secret"));
  assertFalse(response.getBody().getMessage().contains("upstream-secret"));
  assertFalse(handler.handleIllegalState(new IllegalStateException("internal-path")).getBody().getMessage().contains("internal-path"));
 }
 @Test void rateLimitHasRetryAfterHeader() {
  var response=new GlobalExceptionHandler().handleRateLimit(new RateLimitExceededException(15));
  assertEquals(429,response.getStatusCode().value()); assertEquals("15",response.getHeaders().getFirst("Retry-After"));
 }
}
