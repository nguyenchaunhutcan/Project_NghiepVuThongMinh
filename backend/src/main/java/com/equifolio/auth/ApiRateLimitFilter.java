package com.equifolio.auth;

import com.equifolio.common.ApiResponse;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.*;
import jakarta.servlet.http.*;
import java.io.IOException;
import org.springframework.web.filter.OncePerRequestFilter;

/** Installed inside SecurityFilterChain only, after JWT authentication. */
public final class ApiRateLimitFilter extends OncePerRequestFilter {
    private final RequestRateLimiter addresses;
    private final ApiTokenBuckets buckets;
    private final ObjectMapper json;
    public ApiRateLimitFilter(RequestRateLimiter addresses,ApiTokenBuckets buckets,ObjectMapper json){this.addresses=addresses;this.buckets=buckets;this.json=json;}
    @Override protected boolean shouldNotFilter(HttpServletRequest request){return !request.getRequestURI().substring(request.getContextPath().length()).startsWith("/api/");}
    @Override protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain)throws IOException,ServletException{
        String path=request.getRequestURI().substring(request.getContextPath().length());
        try{buckets.check(addresses.clientAddress(request),SecurityUtils.getCurrentUserId().orElse(null),request.getMethod(),path);}
        catch(RateLimitExceededException error){
            response.setStatus(429);response.setContentType("application/json");response.setCharacterEncoding("UTF-8");
            response.setHeader("Retry-After",Long.toString(error.getRetryAfterSeconds()));response.setHeader("Cache-Control","no-store");
            json.writeValue(response.getWriter(),new ApiResponse<>("RATE_LIMITED",error.getMessage(),null));return;
        }
        chain.doFilter(request,response);
    }
}
