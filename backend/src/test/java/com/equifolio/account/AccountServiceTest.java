package com.equifolio.account;

import com.equifolio.auth.PasswordPolicy;
import com.equifolio.profile.*;
import java.util.Optional;
import org.junit.jupiter.api.Test;
import org.springframework.security.crypto.bcrypt.BCryptPasswordEncoder;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class AccountServiceTest {
    final UserRepository users = mock(UserRepository.class);
    final BCryptPasswordEncoder encoder = new BCryptPasswordEncoder(4);
    final AccountService service = new AccountService(users, encoder);
    User user() {
        User u = new User(); u.setId(17L); u.setUsername("investor"); u.setEmail("old@example.test");
        u.setPasswordHash(encoder.encode("old123"));
        when(users.findById(17L)).thenReturn(Optional.of(u));
        when(users.saveAndFlush(u)).thenReturn(u);
        return u;
    }
    @Test void acceptsLegacyPasswordButRequiresLongNewPasswordAndRevokesSessions() {
        User u = user();
        assertThrows(IllegalArgumentException.class, () -> service.changePassword(17L, new ChangePasswordRequest("wrong", "New-password-2026")));
        assertThrows(IllegalArgumentException.class, () -> service.changePassword(17L, new ChangePasswordRequest("old123", "short")));
        verify(users, never()).saveAndFlush(any());
        service.changePassword(17L, new ChangePasswordRequest("old123", "New-password-2026"));
        assertTrue(encoder.matches("New-password-2026", u.getPasswordHash()));
        assertFalse(encoder.matches("old123", u.getPasswordHash()));
        assertEquals(1, u.getCredentialVersion());
        assertThrows(IllegalArgumentException.class, () -> service.changePassword(17L, new ChangePasswordRequest("New-password-2026", "New-password-2026")));
    }
    @Test void identityChangesNeedCurrentPasswordAndAreScopedToAuthenticatedId() {
        User u = user();
        assertThrows(IllegalArgumentException.class, () -> service.update(17L, new UpdateAccountRequest("renamed", "new@example.test", "Tên mới", null)));
        assertEquals("investor", u.getUsername());
        service.update(17L, new UpdateAccountRequest("renamed", "NEW@example.test", " Tên mới ", "old123"));
        assertEquals("renamed", u.getUsername()); assertEquals("new@example.test", u.getEmail());
        assertEquals("Tên mới", u.getDisplayName());
        verify(users, never()).findById(18L);
    }
    @Test void rejectsAnotherUsersCaseInsensitiveIdentityBeforeSaving() {
        User u = user(); User other = new User(); other.setId(18L);
        when(users.findByUsernameIgnoreCase("OTHER")).thenReturn(Optional.of(other));
        assertThrows(IllegalArgumentException.class, () -> service.update(17L, new UpdateAccountRequest("OTHER", u.getEmail(), "Name", "old123")));
        assertEquals("investor", u.getUsername()); verify(users, never()).saveAndFlush(any());
    }
    @Test void nameOnlyChangeDoesNotNeedPasswordAndDoesNotChangeHash() {
        User u = user(); String hash = u.getPasswordHash();
        service.update(17L, new UpdateAccountRequest(u.getUsername(), u.getEmail(), "New Name", null));
        assertEquals(hash, u.getPasswordHash()); assertEquals(0, u.getCredentialVersion());
    }
    @Test void bcryptByteLimitAndUnicodeLengthCannotBeBypassed() {
        assertThrows(IllegalArgumentException.class, () -> PasswordPolicy.validateNew("a".repeat(11)));
        assertThrows(IllegalArgumentException.class, () -> PasswordPolicy.validateNew("a".repeat(73)));
        assertThrows(IllegalArgumentException.class, () -> PasswordPolicy.validateNew("ắ".repeat(25)));
        assertThrows(IllegalArgumentException.class, () -> PasswordPolicy.validateNew("😀".repeat(8)));
        assertDoesNotThrow(() -> PasswordPolicy.validateNew("a".repeat(12)));
        assertDoesNotThrow(() -> PasswordPolicy.validateNew("ắ".repeat(24)));
    }
}
