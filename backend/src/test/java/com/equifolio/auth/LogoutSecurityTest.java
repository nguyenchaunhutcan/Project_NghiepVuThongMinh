package com.equifolio.auth;

import com.equifolio.auth.dto.AuthResponse;
import com.equifolio.profile.User;
import com.equifolio.profile.UserRepository;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class LogoutSecurityTest {
    @Test void logoutUsesAtomicVersionUpdate() {
        UserRepository users = mock(UserRepository.class);
        AuthService service = new AuthService(users, null, null, null, null, null);
        service.logout(17L);
        verify(users).revokeSessions(17L);
        verifyNoMoreInteractions(users);
    }
    @Test void loginResponseSetsCookieWithoutExposingJwtInJson() throws Exception {
        User user = new User(); user.setId(17L); user.setUsername("test");
        AuthResponse result = AuthResponse.of("private-session-token", user, "ok");
        assertEquals("private-session-token", result.token());
        String json = new ObjectMapper().writeValueAsString(result);
        assertFalse(json.contains("private-session-token"));
        assertFalse(new ObjectMapper().readTree(json).has("token"));
        assertEquals(17, new ObjectMapper().readTree(json).get("id").asInt());
    }
}
