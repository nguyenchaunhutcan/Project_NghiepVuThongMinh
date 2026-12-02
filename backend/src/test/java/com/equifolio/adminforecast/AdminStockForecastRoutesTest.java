package com.equifolio.adminforecast;
import com.equifolio.auth.*;
import com.equifolio.common.CorsConfig;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.mockito.Mockito.*;
@WebMvcTest(controllers=AdminStockForecastController.class,properties="ADMIN_FORECAST_USER_ID=4")
@Import({AdminForecastAccess.class,SecurityConfig.class,JwtAuthenticationFilter.class,JwtAuthenticationEntryPoint.class,CorsConfig.class})
class AdminStockForecastRoutesTest {
 @Autowired MockMvc mvc;@MockBean AdminStockForecastService service;
 @MockBean JwtTokenProvider tokens;@MockBean CustomUserDetailsService users;
 private org.springframework.test.web.servlet.request.RequestPostProcessor user(long id,String name){var p=new UserPrincipal(id,name,"test@example.test","unused",id==4?"ADMIN":"USER");return authentication(new UsernamePasswordAuthenticationToken(p,null,p.getAuthorities()));}
 @Test void anonymousAndOtherUsersCannotCallForecastDirectly() throws Exception {
  mvc.perform(get("/api/v1/admin/stock-forecast?ticker=FPT")).andExpect(status().isUnauthorized());
  mvc.perform(get("/api/v1/admin/stock-forecast?ticker=FPT").with(user(1,"investor"))).andExpect(status().isForbidden());
  mvc.perform(get("/api/v1/admin/stock-forecast?ticker=FPT").with(user(99,"admin"))).andExpect(status().isForbidden());
  mvc.perform(get("/api/v1/admin/stock-forecast/access").with(user(1,"investor"))).andExpect(jsonPath("$.data.allowed").value(false));
  verifyNoInteractions(service);
 }
 @Test void existingAdminCanQueryForecast() throws Exception {
  mvc.perform(get("/api/v1/admin/stock-forecast/access").with(user(4,"admin"))).andExpect(jsonPath("$.data.allowed").value(true));
  mvc.perform(get("/api/v1/admin/stock-forecast?ticker=FPT").with(user(4,"admin"))).andExpect(status().isOk());
  verify(service).forecast("FPT");
 }
}
