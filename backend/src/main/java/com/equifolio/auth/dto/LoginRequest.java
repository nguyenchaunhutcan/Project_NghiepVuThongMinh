package com.equifolio.auth.dto;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record LoginRequest(
        @NotBlank(message = "Tên đăng nhập hoặc Email không được để trống")
        @Size(max = 254) String usernameOrEmail,

        @NotBlank(message = "Mật khẩu không được để trống")
        @Size(max = 256) String password
) {}
