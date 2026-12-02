package com.equifolio.auth;

import java.nio.charset.StandardCharsets;

public final class PasswordPolicy {
    private PasswordPolicy() {}
    public static void validateNew(String password) {
        if (password == null || password.isBlank() || password.codePointCount(0, password.length()) < 12) {
            throw new IllegalArgumentException("Mật khẩu mới phải có ít nhất 12 ký tự");
        }
        // BCrypt only accepts the first 72 UTF-8 bytes. Reject instead of truncating.
        if (password.getBytes(StandardCharsets.UTF_8).length > 72) {
            throw new IllegalArgumentException("Mật khẩu quá dài. Tối đa 72 byte; chữ có dấu có thể chiếm nhiều byte.");
        }
    }
}
