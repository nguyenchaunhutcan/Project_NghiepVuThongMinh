package com.equifolio.copilot;

import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.List;

public class CopilotChatRequest {
    @NotBlank(message = "Nội dung câu hỏi không được để trống")
    @Size(max = 2000, message = "Câu hỏi tối đa 2000 ký tự")
    private String message;
    @Null(message = "API key cá nhân không còn được hỗ trợ")
    private String apiKey;
    @NotNull @Size(max = 8)
    private List<@NotNull @Valid Turn> history = List.of();

    public record Turn(@NotBlank @Pattern(regexp = "user|assistant") String role,
                       @NotBlank @Size(max = 2000) String content) {}
    public CopilotChatRequest() {}
    public CopilotChatRequest(String message) { this.message = message; }
    public CopilotChatRequest(String message, String apiKey) { this.message = message; this.apiKey = apiKey; }
    public String getMessage() { return message; }
    public void setMessage(String message) { this.message = message; }
    public String getApiKey() { return apiKey; }
    public void setApiKey(String apiKey) { this.apiKey = apiKey; }
    public List<Turn> getHistory() { return history; }
    public void setHistory(List<Turn> history) { this.history = history; }
}
