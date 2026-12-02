package com.equifolio.market;
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
/** Only the latest observation and its predecessor; avoids loading full price histories. */
public interface MarketQuoteView {
 String getTicker();String getName();String getAssetClass();BigDecimal getPrice();
 LocalDate getTradeDate();Instant getUpdatedAt();BigDecimal getPreviousPrice();
}
