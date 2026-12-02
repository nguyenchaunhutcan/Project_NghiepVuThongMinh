package com.equifolio.market;
import com.equifolio.auth.*;
import com.equifolio.common.CorsConfig;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.web.servlet.MockMvc;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@WebMvcTest(MarketUniverseController.class)
@Import({SecurityConfig.class,JwtAuthenticationFilter.class,JwtAuthenticationEntryPoint.class,CorsConfig.class})
class MarketUniverseRoutesTest {
 @Autowired MockMvc mvc;@MockBean JdbcTemplate jdbc;@MockBean MarketService market;@MockBean JwtTokenProvider tokens;@MockBean CustomUserDetailsService users;
 @Test void membershipAndVerificationArePublicReadOnly()throws Exception{
  when(jdbc.queryForList(anyString(),eq("VN100"),eq("VN100"))).thenReturn(List.of(Map.of("ticker","FPT","universe","VN100","verification","PROVIDER_REPORTED","as_of","2026-10-26")));
  mvc.perform(get("/api/v1/market/universe")).andExpect(status().isOk()).andExpect(jsonPath("$.data[0].ticker").value("FPT")).andExpect(jsonPath("$.data[0].verification").value("PROVIDER_REPORTED"));
 }
 @Test @SuppressWarnings("unchecked") void stockViewNeverUsesTheVndCashQuote()throws Exception{
  when(market.getLatestMarketPriceDtos()).thenReturn(List.of(new MarketPriceDto("VND","Cash","CASH",java.math.BigDecimal.ONE,null,null,0.0,0.0)));
  when(jdbc.query(anyString(),any(org.springframework.jdbc.core.RowMapper.class))).thenReturn(List.of(new MarketUniverseController.StockQuote("VND","VNDIRECT","STOCK",java.math.BigDecimal.valueOf(19000),java.time.LocalDate.parse("2026-10-26"),java.time.Instant.EPOCH,-1.0,-200.0,false)));
  mvc.perform(get("/api/v1/market/stock-prices")).andExpect(status().isOk()).andExpect(jsonPath("$.data.length()").value(1)).andExpect(jsonPath("$.data[0].price").value(19000)).andExpect(jsonPath("$.data[0].assetClass").value("STOCK")).andExpect(jsonPath("$.data[0].simulationAvailable").value(false));
 }
 @Test void invalidUniverseRejectedBeforeDatabase()throws Exception{
  mvc.perform(get("/api/v1/market/universe?group=INVALID")).andExpect(status().isBadRequest());verifyNoInteractions(jdbc);
 }
 @Test void vn30UsesItsOwnMembership()throws Exception{
  when(jdbc.queryForList(anyString(),eq("VN30"),eq("VN30"))).thenReturn(List.of(Map.of("ticker","FPT","universe","VN30")));
  mvc.perform(get("/api/v1/market/universe?group=VN30")).andExpect(status().isOk()).andExpect(jsonPath("$.data[0].universe").value("VN30"));
 }
}
