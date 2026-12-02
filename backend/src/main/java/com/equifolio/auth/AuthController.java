package com.equifolio.auth;

import com.equifolio.auth.dto.AuthResponse;
import com.equifolio.auth.dto.LoginRequest;
import com.equifolio.auth.dto.RegisterRequest;
import com.equifolio.common.ApiResponse;
import com.equifolio.profile.User;
import jakarta.validation.Valid;
import org.springframework.http.HttpHeaders;
import org.springframework.http.ResponseCookie;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import jakarta.servlet.http.HttpServletRequest;
import org.springframework.security.web.csrf.CsrfToken;
import java.util.Map;

@RestController
@RequestMapping("/api/v1/auth")
public class AuthController {

    private final AuthService authService;
    private final BrowserCookiePolicy cookies;
    private final RequestRateLimiter limits;
    public AuthController(AuthService authService, BrowserCookiePolicy cookies, RequestRateLimiter limits) {
        this.authService = authService; this.cookies = cookies; this.limits = limits;
    }
    @GetMapping("/csrf")
    public ResponseEntity<ApiResponse<Map<String, String>>> csrf(CsrfToken token) {
        return ResponseEntity.ok().header("Cache-Control", "no-store")
            .body(ApiResponse.success(Map.of("token", token.getToken(), "headerName", token.getHeaderName())));
    }

    @PostMapping("/register")
    public ResponseEntity<ApiResponse<AuthResponse>> register(@Valid @RequestBody RegisterRequest request, HttpServletRequest http) {
        limits.register(limits.clientAddress(http));
        AuthResponse response = authService.register(request);
        ResponseCookie cookie = cookies.auth(response.token(), http);
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, cookie.toString(), cookies.clearCsrf(http).toString())
                .body(ApiResponse.success("Đăng ký tài khoản thành công", response));
    }

    @PostMapping("/login")
    public ResponseEntity<ApiResponse<AuthResponse>> login(@Valid @RequestBody LoginRequest request, HttpServletRequest http) {
        limits.login(request.usernameOrEmail(), limits.clientAddress(http));
        AuthResponse response = authService.login(request);
        ResponseCookie cookie = cookies.auth(response.token(), http);
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, cookie.toString(), cookies.clearCsrf(http).toString())
                .body(ApiResponse.success("Đăng nhập thành công", response));
    }

    @PostMapping("/logout")
    public ResponseEntity<ApiResponse<Void>> logout(HttpServletRequest http) {
        SecurityUtils.getCurrentUserId().ifPresent(authService::logout);
        ResponseCookie cookie = cookies.clearAuth(http);
        return ResponseEntity.ok()
                .header(HttpHeaders.SET_COOKIE, cookie.toString(), cookies.clearCsrf(http).toString())
                .body(ApiResponse.success("Đã đăng xuất tất cả phiên của tài khoản", null));
    }

    @GetMapping("/me")
    public ResponseEntity<ApiResponse<User>> getCurrentUser() {
        Long userId = SecurityUtils.getCurrentUserId().orElse(null);
        if (userId == null) {
            return ResponseEntity.status(401).body(ApiResponse.error("Chưa đăng nhập hoặc phiên làm việc đã hết hạn"));
        }
        User user = authService.getCurrentUser(userId);
        return ResponseEntity.ok(ApiResponse.success("Lấy thông tin người dùng thành công", user));
    }
}
