package com.equifolio.account;

import com.equifolio.auth.PasswordPolicy;
import com.equifolio.profile.User;
import com.equifolio.profile.UserRepository;
import java.util.Locale;
import org.springframework.http.HttpStatus;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

@Service
public class AccountService {
    private final UserRepository users;
    private final PasswordEncoder encoder;
    public AccountService(UserRepository users, PasswordEncoder encoder) { this.users = users; this.encoder = encoder; }
    public User get(Long id) {
        return users.findById(id).orElseThrow(() -> new ResponseStatusException(HttpStatus.UNAUTHORIZED, "Phiên đăng nhập không còn hợp lệ"));
    }
    @Transactional
    public User update(Long id, UpdateAccountRequest request) {
        User user = get(id);
        String username = request.username().trim();
        String email = request.email().trim().toLowerCase(Locale.ROOT);
        if (!username.equals(user.getUsername()) || !email.equals(user.getEmail())) {
            verifyPassword(user, request.currentPassword());
        }
        if (users.findByUsernameIgnoreCase(username).filter(other -> !other.getId().equals(id)).isPresent())
            throw new IllegalArgumentException("Tên đăng nhập đã được sử dụng");
        if (users.findByEmailIgnoreCase(email).filter(other -> !other.getId().equals(id)).isPresent())
            throw new IllegalArgumentException("Email đã được sử dụng");
        user.setUsername(username);
        user.setEmail(email);
        user.setDisplayName(request.displayName() == null ? null : request.displayName().trim());
        return users.saveAndFlush(user);
    }
    @Transactional
    public void changePassword(Long id, ChangePasswordRequest request) {
        User user = get(id);
        verifyPassword(user, request.currentPassword());
        PasswordPolicy.validateNew(request.newPassword());
        if (encoder.matches(request.newPassword(), user.getPasswordHash()))
            throw new IllegalArgumentException("Mật khẩu mới phải khác mật khẩu hiện tại");
        user.setPasswordHash(encoder.encode(request.newPassword()));
        user.setCredentialVersion(user.getCredentialVersion() + 1);
        users.saveAndFlush(user);
    }
    private void verifyPassword(User user, String password) {
        if (password == null || password.isBlank() || !encoder.matches(password, user.getPasswordHash()))
            throw new IllegalArgumentException("Mật khẩu hiện tại không chính xác");
    }
}
