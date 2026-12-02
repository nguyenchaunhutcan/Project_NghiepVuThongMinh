package com.equifolio.forecast;
import com.equifolio.auth.*;
import com.equifolio.common.CorsConfig;
import com.equifolio.subscription.*;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
import static org.mockito.Mockito.*;
@WebMvcTest(controllers={ProStockForecastController.class,SubscriptionController.class})
@Import({SecurityConfig.class,JwtAuthenticationFilter.class,JwtAuthenticationEntryPoint.class,CorsConfig.class,ForecastAccessAdvice.class})
class ProForecastRoutesTest {
 @Autowired MockMvc mvc;@MockBean SubscriptionService subscriptions;@MockBean ProStockForecastService forecasts;
 @MockBean JwtTokenProvider tokens;@MockBean CustomUserDetailsService users;
 private org.springframework.test.web.servlet.request.RequestPostProcessor user(long id){var p=new UserPrincipal(id,"user"+id,"example@example.test","unused");return authentication(new UsernamePasswordAuthenticationToken(p,null,p.getAuthorities()));}
 @Test void anonymousAndFreeCannotReachModelInference()throws Exception{
  mvc.perform(get("/api/v1/stock-forecasts/rbf?ticker=FPT")).andExpect(status().isUnauthorized());
  doThrow(new ResponseStatusException(HttpStatus.FORBIDDEN,"Pro required")).when(subscriptions).requirePro(1);
  mvc.perform(get("/api/v1/stock-forecasts/rbf?ticker=FPT").with(user(1))).andExpect(status().isForbidden());verifyNoInteractions(forecasts);
 }
 @Test void proCanCallEachModelAndBreakerResponseKeeps503()throws Exception{
  for(String model:new String[]{"logistic","catboost","rbf"})mvc.perform(get("/api/v1/stock-forecasts/"+model+"?ticker=FPT").with(user(2))).andExpect(status().isOk());
  when(forecasts.forecast("rbf","FPT")).thenThrow(new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Retry later"));
  mvc.perform(get("/api/v1/stock-forecasts/rbf?ticker=FPT").with(user(2))).andExpect(status().isServiceUnavailable()).andExpect(header().string("Retry-After","30"));
 }
 @Test void demoMutationRequiresCsrfAndIdempotencyKey()throws Exception{
  mvc.perform(post("/api/v1/subscription/demo/checkout").with(user(1)).contentType("application/json").content("{\"success\":true}")).andExpect(status().isForbidden());
  mvc.perform(post("/api/v1/subscription/demo/checkout").with(user(1)).with(csrf()).contentType("application/json").content("{\"success\":true}")).andExpect(status().isBadRequest());
  mvc.perform(post("/api/v1/subscription/demo/checkout").with(user(1)).with(csrf()).header("Idempotency-Key",java.util.UUID.randomUUID()).contentType("application/json").content("{\"success\":true}")).andExpect(status().isOk());
 }
}
