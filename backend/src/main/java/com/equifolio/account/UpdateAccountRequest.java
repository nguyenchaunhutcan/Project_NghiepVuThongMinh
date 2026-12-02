package com.equifolio.account;
import jakarta.validation.constraints.*;
public record UpdateAccountRequest(
    @NotBlank @Size(min = 3, max = 50) @Pattern(regexp = "[a-zA-Z0-9_.-]+", message = "Tên đăng nhập chỉ gồm chữ không dấu, số, dấu chấm, gạch dưới hoặc gạch ngang") String username,
    @NotBlank @Email @Size(max = 100) String email,
    @Size(max = 100) String displayName,
    @Size(max = 200) String currentPassword
) {}
