package com.equifolio.account;

import com.equifolio.auth.*;
import com.equifolio.common.CorsConfig;
import com.equifolio.profile.User;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest({AccountController.class, AuthController.class})
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, JwtAuthenticationEntryPoint.class, CorsConfig.class})
class AccountRoutesTest {
    @Autowired MockMvc mvc;
    @MockBean AccountService accounts;
    @MockBean AuthService auth;
    @MockBean JwtTokenProvider tokens;
    @MockBean CustomUserDetailsService users;
    RequestPostProcessor user() {
        var p = new UserPrincipal(17L, "investor", "a@example.test", "hash");
        return authentication(new UsernamePasswordAuthenticationToken(p, null, p.getAuthorities()));
    }
    @Test void registrationRejectsLegacyLengthPasswordsBeforeCreatingAccounts() throws Exception {
        mvc.perform(post("/api/v1/auth/register").with(csrf()).contentType("application/json")
            .content("{\"username\":\"newuser\",\"email\":\"new@example.test\",\"password\":\"123456\"}"))
            .andExpect(status().isBadRequest());
        verifyNoInteractions(auth);
    }
    @Test void anonymousCannotReadOrWriteAccount() throws Exception {
        mvc.perform(get("/api/v1/account/me")).andExpect(status().isUnauthorized());
        mvc.perform(put("/api/v1/account/profile").with(csrf()).contentType("application/json").content("{}")).andExpect(status().isUnauthorized());
        mvc.perform(post("/api/v1/account/password").with(csrf()).contentType("application/json").content("{}")).andExpect(status().isUnauthorized());
        verifyNoInteractions(accounts);
    }
    @Test void enforcesPasswordLengthOnServerAndClearsCookieOnlyOnSuccess() throws Exception {
        mvc.perform(post("/api/v1/account/password").with(csrf()).with(user()).contentType("application/json")
            .content("{\"currentPassword\":\"old123\",\"newPassword\":\"short\"}")).andExpect(status().isBadRequest());
        verifyNoInteractions(accounts);
        mvc.perform(post("/api/v1/account/password").with(csrf()).with(user()).contentType("application/json")
            .content("{\"currentPassword\":\"old123\",\"newPassword\":\"Long-password-2026\"}"))
            .andExpect(status().isOk()).andExpect(header().string("Set-Cookie", org.hamcrest.Matchers.containsString("Max-Age=0")));
        verify(accounts).changePassword(eq(17L), any());
    }
    @Test void databaseIdentityConflictReturnsSafeMessage() throws Exception {
        when(accounts.update(eq(17L), any())).thenThrow(new org.springframework.dao.DataIntegrityViolationException("private SQL"));
        mvc.perform(put("/api/v1/account/profile").with(csrf()).with(user()).contentType("application/json")
            .content("{\"username\":\"investor\",\"email\":\"a@example.test\"}"))
            .andExpect(status().isConflict()).andExpect(content().string(org.hamcrest.Matchers.not(org.hamcrest.Matchers.containsString("private SQL"))));
    }
    @Test void payloadCannotSelectAnotherAccountId() throws Exception {
        when(accounts.update(eq(17L), any())).thenReturn(new User());
        mvc.perform(put("/api/v1/account/profile").with(csrf()).with(user()).contentType("application/json")
            .content("{\"id\":99,\"username\":\"investor\",\"email\":\"a@example.test\",\"displayName\":\"Name\"}"))
            .andExpect(status().isOk());
        verify(accounts).update(eq(17L), any()); verify(accounts, never()).update(eq(99L), any());
    }
}
