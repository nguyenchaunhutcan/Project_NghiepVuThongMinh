package com.equifolio.auth;
import com.equifolio.common.CorsConfig;
import com.equifolio.auth.dto.AuthResponse;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.junit.jupiter.api.Assertions.*;
@WebMvcTest(AuthController.class)
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, JwtAuthenticationEntryPoint.class, CorsConfig.class})
class CsrfFlowTest {
 @Autowired MockMvc mvc; @Autowired ObjectMapper json;
 @MockBean AuthService auth; @MockBean JwtTokenProvider tokens; @MockBean CustomUserDetailsService users;
 @Test void actualMaskedTokenAllowsLoginAndMissingTokenNeverReachesService() throws Exception {
  var body="{\"usernameOrEmail\":\"csrf-user\",\"password\":\"password-12345\"}";
  mvc.perform(post("/api/v1/auth/login").contentType("application/json").content(body))
   .andExpect(status().isForbidden()).andExpect(jsonPath("$.status").value("CSRF_INVALID"));
  verifyNoInteractions(auth);
  var protection=mvc.perform(get("/api/v1/auth/csrf")).andExpect(status().isOk()).andReturn().getResponse();
  var cookie=protection.getCookie("XSRF-TOKEN"); assertNotNull(cookie); assertTrue(cookie.isHttpOnly());
  var data=json.readTree(protection.getContentAsString()).get("data");
  when(auth.login(any())).thenReturn(new AuthResponse("signed-test-token","Bearer",1L,"csrf-user","a@example.test",50,"balanced","ok"));
  mvc.perform(post("/api/v1/auth/login").cookie(cookie).header(data.get("headerName").asText(),data.get("token").asText()).contentType("application/json").content(body))
   .andExpect(status().isOk()).andExpect(header().stringValues("Set-Cookie", org.hamcrest.Matchers.hasItem(org.hamcrest.Matchers.containsString("access_token="))));
  verify(auth).login(any());
 }
 @Test void publicHostGetsSecureHostCookieAndForeignOriginIsRejected() throws Exception {
  mvc.perform(get("/api/v1/auth/csrf").with(req->{req.setServerName("caotuonghung.id.vn"); return req;}))
   .andExpect(status().isOk()).andExpect(cookie().secure("__Host-XSRF-TOKEN",true));
  mvc.perform(post("/api/v1/auth/logout").header("Origin","https://evil.example")) .andExpect(status().isForbidden());
 }
}
