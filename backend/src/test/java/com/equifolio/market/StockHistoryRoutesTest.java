package com.equifolio.market;
import com.equifolio.auth.*;
import com.equifolio.common.CorsConfig;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.core.RowMapper;
import org.springframework.test.web.servlet.MockMvc;
import static org.mockito.Mockito.*;
import static org.mockito.ArgumentMatchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;
@WebMvcTest(StockHistoryController.class)
@Import({SecurityConfig.class,JwtAuthenticationFilter.class,JwtAuthenticationEntryPoint.class,CorsConfig.class})
class StockHistoryRoutesTest {
 @Autowired MockMvc mvc;
 @MockBean JdbcTemplate jdbc;
 @MockBean JwtTokenProvider tokens;
 @MockBean CustomUserDetailsService users;
 @Test void invalidTickerIsRejectedBeforeQuery()throws Exception{
  mvc.perform(get("/api/v1/market/stock-history").param("ticker","FPT'; DROP TABLE users;--")).andExpect(status().isBadRequest());verifyNoInteractions(jdbc);
 }
 @Test @SuppressWarnings("unchecked") void historyIsPublicReadOnlyAndNormalizesTicker()throws Exception{
  when(jdbc.query(contains("LIMIT 800"),any(RowMapper.class),eq("FPT"),eq("FPT"),eq("FPT"))).thenReturn(List.of(new StockHistoryController.StockBar(LocalDate.parse("2026-10-23"),BigDecimal.valueOf(100000))));
  mvc.perform(get("/api/v1/market/stock-history").param("ticker"," fpt ")).andExpect(status().isOk()).andExpect(header().string("Cache-Control","max-age=60")).andExpect(jsonPath("$.data[0].date").value("2026-10-23")).andExpect(jsonPath("$.data[0].close").value(100000)).andExpect(jsonPath("$.data[0].open").doesNotExist());
 }
 @Test @SuppressWarnings("unchecked") void fullCandleFieldsAreReturnedFromSameObservation()throws Exception{
  when(jdbc.query(contains("LIMIT 800"),any(RowMapper.class),eq("VND"),eq("VND"),eq("VND"))).thenReturn(List.of(new StockHistoryController.StockBar(LocalDate.parse("2026-10-23"),BigDecimal.valueOf(19000),BigDecimal.valueOf(18500),BigDecimal.valueOf(19500),BigDecimal.valueOf(18000),BigDecimal.valueOf(1000000),"DNSE")));
  mvc.perform(get("/api/v1/market/stock-history?ticker=VND")).andExpect(status().isOk()).andExpect(jsonPath("$.data[0].open").value(18500)).andExpect(jsonPath("$.data[0].high").value(19500)).andExpect(jsonPath("$.data[0].low").value(18000)).andExpect(jsonPath("$.data[0].volume").value(1000000)).andExpect(jsonPath("$.data[0].source").value("DNSE"));
 }
}
