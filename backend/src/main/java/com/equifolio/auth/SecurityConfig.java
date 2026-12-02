package com.equifolio.auth;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.authentication.AuthenticationManager;
import org.springframework.security.config.annotation.authentication.configuration.AuthenticationConfiguration;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configuration.EnableWebSecurity;
import org.springframework.beans.factory.annotation.Value;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.equifolio.common.ApiResponse;
import org.springframework.security.web.csrf.CsrfException;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.cors.CorsConfigurationSource;

@Configuration
@EnableWebSecurity
@EnableMethodSecurity
public class SecurityConfig {

    private final JwtAuthenticationFilter jwtAuthenticationFilter;
    private final JwtAuthenticationEntryPoint unauthorizedHandler;
    private final CorsConfigurationSource corsConfigurationSource;

    public SecurityConfig(JwtAuthenticationFilter jwtAuthenticationFilter,
                          JwtAuthenticationEntryPoint unauthorizedHandler,
                          CorsConfigurationSource corsConfigurationSource) {
        this.jwtAuthenticationFilter = jwtAuthenticationFilter;
        this.unauthorizedHandler = unauthorizedHandler;
        this.corsConfigurationSource = corsConfigurationSource;
    }

    @Bean
    public PasswordEncoder passwordEncoder() {
        return new BCryptPasswordEncoder();
    }

    @Bean
    public AuthenticationManager authenticationManager(AuthenticationConfiguration authConfig) throws Exception {
        return authConfig.getAuthenticationManager();
    }

    @Bean
    public BrowserCookiePolicy browserCookiePolicy(@Value("${app.security.cookie-secure:auto}") String mode,
                                                    @Value("${jwt.expiration:86400000}") long expiration) {
        return new BrowserCookiePolicy(mode, expiration);
    }
    @Bean
    public RequestRateLimiter requestRateLimiter(@Value("${app.security.trusted-proxy-host:}") String proxy,
            @Value("${app.security.login-limit:8}") int login,
            @Value("${app.security.chat-minute-limit:5}") int minute,
            @Value("${app.security.chat-day-limit:200}") int day) {
        return new RequestRateLimiter(proxy, login, minute, day);
    }
    @Bean
    public ApiTokenBuckets apiTokenBuckets(
            @Value("${app.security.api-ip-per-minute:600}") int ipRate,
            @Value("${app.security.api-ip-burst:120}") int ipBurst,
            @Value("${app.security.api-user-per-minute:240}") int userRate,
            @Value("${app.security.api-user-burst:60}") int userBurst,
            @Value("${app.security.api-heavy-per-minute:30}") int heavyRate,
            @Value("${app.security.api-heavy-burst:10}") int heavyBurst,
            @Value("${app.security.api-write-per-minute:60}") int writeRate,
            @Value("${app.security.api-write-burst:15}") int writeBurst) {
        return new ApiTokenBuckets(ipRate,ipBurst,userRate,userBurst,heavyRate,heavyBurst,writeRate,writeBurst);
    }
    @Bean
    public SecurityFilterChain filterChain(HttpSecurity http, BrowserCookiePolicy cookies, ObjectMapper json, RequestRateLimiter limits, ApiTokenBuckets buckets) throws Exception {
        http
                .cors(cors -> cors.configurationSource(corsConfigurationSource))
                .csrf(csrf -> csrf.csrfTokenRepository(new BrowserCsrfRepository(cookies)))
                .exceptionHandling(exception -> exception.authenticationEntryPoint(unauthorizedHandler)
                    .accessDeniedHandler((request, response, error) -> {
                        response.setStatus(403); response.setContentType("application/json"); response.setCharacterEncoding("UTF-8");
                        response.setHeader("Cache-Control", "no-store");
                        json.writeValue(response.getWriter(), error instanceof CsrfException
                            ? new ApiResponse<>("CSRF_INVALID", "Phiên bảo vệ đã thay đổi. Vui lòng thử lại.", null)
                            : ApiResponse.error("Bạn không có quyền thực hiện thao tác này."));
                    }))
                .sessionManagement(session -> session.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers(HttpMethod.OPTIONS, "/**").permitAll()
                        .requestMatchers("/api/v1/auth/**").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/v1/market/**").permitAll()
                        .requestMatchers("/api/v1/market/**", "/api/v1/copilot/key").denyAll()
                        .requestMatchers("/error").permitAll()
                        .anyRequest().authenticated()
                );

        http.addFilterBefore(jwtAuthenticationFilter, UsernamePasswordAuthenticationFilter.class);
        http.addFilterAfter(new ApiRateLimitFilter(limits, buckets, json), JwtAuthenticationFilter.class);

        return http.build();
    }
}
