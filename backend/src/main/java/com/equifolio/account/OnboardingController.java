package com.equifolio.account;

import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;

@RestController
@RequestMapping("/api/v1/account/onboarding")
public class OnboardingController {
    private final OnboardingService service;
    public OnboardingController(OnboardingService service) { this.service = service; }
    @GetMapping
    public ResponseEntity<ApiResponse<OnboardingService.Progress>> get() {
        return ResponseEntity.ok().cacheControl(CacheControl.noStore()).body(ApiResponse.success(service.get(SecurityUtils.requireCurrentUserId())));
    }
    @PutMapping("/{step}")
    public ApiResponse<OnboardingService.Progress> advance(@PathVariable int step) {
        return ApiResponse.success(service.advance(SecurityUtils.requireCurrentUserId(), step));
    }
}
