package com.equifolio.copilot;

import java.time.Instant;
import java.util.List;

public class CopilotChatResponse {
    public record Evidence(String id, String kind, String title, String excerpt, String url) {}
    private String reply;
    private Instant timestamp = Instant.now();
    private List<String> referenceSources = List.of();
    private List<Evidence> sources = List.of();
    private String mode = "AI";
    private String retrievalStatus = "EMPTY";

    public CopilotChatResponse() {}
    public CopilotChatResponse(String reply, List<String> referenceSources) {
        this.reply = reply; this.referenceSources = referenceSources;
    }
    public String getReply() { return reply; }
    public void setReply(String reply) { this.reply = reply; }
    public Instant getTimestamp() { return timestamp; }
    public void setTimestamp(Instant timestamp) { this.timestamp = timestamp; }
    public List<String> getReferenceSources() { return referenceSources; }
    public void setReferenceSources(List<String> referenceSources) { this.referenceSources = referenceSources; }
    public List<Evidence> getSources() { return sources; }
    public void setSources(List<Evidence> sources) { this.sources = List.copyOf(sources); }
    public String getMode() { return mode; }
    public void setMode(String mode) { this.mode = mode; }
    public String getRetrievalStatus() { return retrievalStatus; }
    public void setRetrievalStatus(String status) { this.retrievalStatus = status; }
}
