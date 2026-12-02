package com.equifolio.auth;

import com.equifolio.profile.User;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.*;
import org.springframework.security.core.context.SecurityContextHolder;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AccountSessionTest {
    final JwtTokenProvider tokens = new JwtTokenProvider("test-secret-for-account-settings-32-characters", 60000);
    final CustomUserDetailsService users = mock(CustomUserDetailsService.class);
    @AfterEach void clearContext() { SecurityContextHolder.clearContext(); }
    @Test void passwordVersionRevokesExistingTokenAndNewLoginWorks() throws Exception {
        User u = new User(); u.setId(17L); u.setUsername("investor"); u.setPasswordHash("hash");
        String old = tokens.generateToken(17L, "investor");
        u.setCredentialVersion(1);
        when(users.loadUserById(17L)).thenReturn(UserPrincipal.create(u));
        var filter = new JwtAuthenticationFilter(tokens, users);
        var req = new MockHttpServletRequest(); req.addHeader("Authorization", "Bearer " + old);
        filter.doFilter(req, new MockHttpServletResponse(), (r, s) -> assertNull(SecurityContextHolder.getContext().getAuthentication()));
        var next = new MockHttpServletRequest(); next.addHeader("Authorization", "Bearer " + tokens.generateToken(17L, "investor", 1));
        filter.doFilter(next, new MockHttpServletResponse(), (r, s) -> assertNotNull(SecurityContextHolder.getContext().getAuthentication()));
    }
    @Test void serializationNeverExposesPasswordOrVersionFields() throws Exception {
        User u = new User(); u.setPasswordHash("private hash"); u.setCredentialVersion(3);
        var json = new com.fasterxml.jackson.databind.ObjectMapper().registerModule(new com.fasterxml.jackson.datatype.jsr310.JavaTimeModule()).writeValueAsString(u);
        assertFalse(json.contains("passwordHash")); assertFalse(json.contains("credentialVersion")); assertFalse(json.contains("rowVersion"));
    }
}
