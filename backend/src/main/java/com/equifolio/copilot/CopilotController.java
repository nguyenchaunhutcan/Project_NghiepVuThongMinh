package com.equifolio.copilot;

import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import jakarta.validation.Valid;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.Map;

@RestController
@RequestMapping("/api/v1/copilot")
public class CopilotController {

    private final CopilotService copilotService;
    private final AiUsageLimiter usage;
    private final com.equifolio.auth.RequestRateLimiter limits;

    public CopilotController(CopilotService copilotService, com.equifolio.auth.RequestRateLimiter limits, AiUsageLimiter usage) {
        this.copilotService = copilotService; this.limits = limits; this.usage = usage;
    }

    @PostMapping("/chat")
    public ResponseEntity<ApiResponse<CopilotChatResponse>> chat(@Valid @RequestBody CopilotChatRequest request) {
        Long userId = SecurityUtils.requireCurrentUserId();
        limits.beginChat(userId);
        try {
            usage.consume(userId);
            CopilotChatResponse response = copilotService.processMessage(userId, request.getMessage(), request.getHistory());
            return ResponseEntity.ok(ApiResponse.success(response));
        } finally { limits.endChat(userId); }
    }

    @GetMapping("/status")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getStatus() {
        Map<String, Object> status = Map.of(
                "hasApiKey", copilotService.hasApiKey(),
                "model", copilotService.getModelName(),
                "provider", copilotService.getProviderName(),
                "authMode", copilotService.getAuthMode(),
                "serviceAccountLoaded", copilotService.isServiceAccountLoaded()
        );
        return ResponseEntity.ok(ApiResponse.success(status));
    }

}
