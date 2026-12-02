package com.equifolio.auth;

public final class RateLimitExceededException extends RuntimeException {
    private final long retryAfterSeconds;
    public RateLimitExceededException(long seconds) {
        super("Bạn thao tác quá nhanh. Vui lòng thử lại sau " + seconds + " giây.");
        retryAfterSeconds = seconds;
    }
    public RateLimitExceededException(long seconds, String message) {
        super(message);
        retryAfterSeconds = seconds;
    }
    public long getRetryAfterSeconds() { return retryAfterSeconds; }
}
