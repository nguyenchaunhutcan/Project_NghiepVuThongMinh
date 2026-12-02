package com.equifolio.account;
import jakarta.validation.constraints.*;
public record ChangePasswordRequest(
    @NotBlank @Size(max = 200) String currentPassword,
    @NotBlank @Size(min = 12, max = 72, message = "Mật khẩu mới phải có từ 12 đến 72 ký tự") String newPassword
) {}
