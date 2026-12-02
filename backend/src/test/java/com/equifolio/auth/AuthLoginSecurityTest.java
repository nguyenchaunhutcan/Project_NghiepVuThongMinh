package com.equifolio.auth;

import com.equifolio.auth.dto.LoginRequest;
import com.equifolio.profile.*;
import com.equifolio.ledger.AccountRepository;
import com.equifolio.market.AssetRepository;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.CsvSource;
import org.springframework.security.authentication.BadCredentialsException;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AuthLoginSecurityTest {
    final UserRepository users = mock(UserRepository.class);
    final JwtTokenProvider tokens = mock(JwtTokenProvider.class);
    final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder(4);
    final AuthService service = new AuthService(users, mock(PortfolioTargetRepository.class),
            mock(AccountRepository.class), mock(AssetRepository.class), encoder, tokens);

    @ParameterizedTest
    @CsvSource({"alex_nguyen,123456", "alex_nguyen,password123",
            "alex.nguyen@equifolio.vn,123456", "alex.nguyen@equifolio.vn,password123",
            "ordinary,wrong-password"})
    void fixedPasswordsCannotBypassStoredHash(String identifier, String password) {
        User user = user(identifier.contains("@") ? "renamed-demo" : identifier);
        String hash = user.getPasswordHash();
        when(users.findByUsernameIgnoreCase(identifier)).thenReturn(identifier.contains("@") ? Optional.empty() : Optional.of(user));
        if (identifier.contains("@")) when(users.findByEmailIgnoreCase(identifier)).thenReturn(Optional.of(user));

        assertThrows(BadCredentialsException.class, () -> service.login(new LoginRequest(identifier, password)));
        assertEquals(hash, user.getPasswordHash());
        verify(users, never()).save(any());
        verifyNoInteractions(tokens);
    }

    @Test void correctStoredPasswordStillWorksWithoutRewritingHash() {
        User user = user("alex_nguyen");
        String hash = user.getPasswordHash();
        when(users.findByUsernameIgnoreCase("alex_nguyen")).thenReturn(Optional.of(user));
        when(tokens.generateToken(7L, "alex_nguyen", 0)).thenReturn("test-session");
        assertEquals("test-session", service.login(new LoginRequest("alex_nguyen", "Actual-password-2026")).token());
        assertEquals(hash, user.getPasswordHash());
        verify(users, never()).save(any());
    }

    private User user(String username) {
        User user = new User(); user.setId(7L); user.setUsername(username);
        user.setEmail("alex.nguyen@equifolio.vn");
        user.setPasswordHash(encoder.encode("Actual-password-2026"));
        return user;
    }
}
