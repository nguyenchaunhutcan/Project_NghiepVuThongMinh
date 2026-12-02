package com.equifolio.account;

import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import com.equifolio.profile.User;
import jakarta.validation.Valid;
import com.equifolio.auth.BrowserCookiePolicy;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;

@RestController
@RequestMapping("/api/v1/account")
public class AccountController {
    private final AccountService service;
    private final BrowserCookiePolicy cookies;
    public AccountController(AccountService service, BrowserCookiePolicy cookies) { this.service = service; this.cookies = cookies; }
    private Long currentId() {
        return SecurityUtils.getCurrentUserId().orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Vui lòng đăng nhập"));
    }
    @GetMapping("/me")
    public ApiResponse<User> me() { return ApiResponse.success("Thông tin tài khoản", service.get(currentId())); }
    @PutMapping("/profile")
    public ApiResponse<User> update(@Valid @RequestBody UpdateAccountRequest request) {
        return ApiResponse.success("Đã cập nhật thông tin", service.update(currentId(), request));
    }
    @PostMapping("/password")
    public ResponseEntity<ApiResponse<Void>> changePassword(@Valid @RequestBody ChangePasswordRequest request, HttpServletRequest http) {
        service.changePassword(currentId(), request);
        var cookie = cookies.clearAuth(http);
        return ResponseEntity.ok().header(HttpHeaders.SET_COOKIE, cookie.toString(), cookies.clearCsrf(http).toString())
            .body(ApiResponse.success("Đã đổi mật khẩu. Vui lòng đăng nhập lại.", null));
    }
}
