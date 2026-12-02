package com.equifolio.market;

import com.equifolio.common.ApiResponse;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Locale;
import org.springframework.http.ResponseEntity;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.web.bind.annotation.*;

/** Read only, bounded history from the same internal prices used by the market table. */
@RestController
@RequestMapping("/api/v1/market")
public class StockHistoryController {
    private final JdbcTemplate jdbc;
    public StockHistoryController(JdbcTemplate jdbc) { this.jdbc = jdbc; }
    public record StockBar(LocalDate date, BigDecimal close,BigDecimal open,BigDecimal high,BigDecimal low,BigDecimal volume,String source) {
        public StockBar(LocalDate date,BigDecimal close){this(date,close,null,null,null,null,"CLOSE_ONLY");}
    }
    @GetMapping("/stock-history")
    public ResponseEntity<ApiResponse<List<StockBar>>> history(@RequestParam String ticker) {
        String clean = ticker.trim().toUpperCase(Locale.ROOT);
        if (!clean.matches("[A-Z0-9]{2,12}"))
            return ResponseEntity.badRequest().body(ApiResponse.error("Mã chứng khoán không hợp lệ."));
        var rows = jdbc.query("""
            SELECT trade_date, price,open_price,high_price,low_price,volume,source FROM (
              SELECT b.trade_date,b.close_price AS price,b.open_price,b.high_price,b.low_price,b.volume,b.provider AS source
              FROM market_stock_daily_bars b WHERE b.ticker=?
              UNION ALL
              SELECT p.trade_date,p.price,null,null,null,null,'CLOSE_ONLY' FROM market_prices p JOIN assets a ON a.ticker=p.ticker
              WHERE p.ticker=? AND a.asset_class='STOCK' AND p.price>0
                AND NOT EXISTS(SELECT 1 FROM market_stock_daily_bars b WHERE b.ticker=p.ticker AND b.trade_date=p.trade_date)
              UNION ALL
              SELECT o.trade_date,o.price,null,null,null,null,'CLOSE_ONLY' FROM market_stock_observations o WHERE o.ticker=?
                AND NOT EXISTS(SELECT 1 FROM market_stock_daily_bars b WHERE b.ticker=o.ticker AND b.trade_date=o.trade_date)
              ORDER BY trade_date DESC LIMIT 800
            ) recent ORDER BY trade_date ASC
            """, (rs, n) -> new StockBar(rs.getDate(1).toLocalDate(), rs.getBigDecimal(2),rs.getBigDecimal(3),rs.getBigDecimal(4),rs.getBigDecimal(5),rs.getBigDecimal(6),rs.getString(7)), clean,clean,clean);
        return ResponseEntity.ok().cacheControl(org.springframework.http.CacheControl.maxAge(java.time.Duration.ofMinutes(1)))
            .body(ApiResponse.success(rows));
    }
}
