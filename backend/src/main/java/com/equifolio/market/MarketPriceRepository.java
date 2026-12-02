package com.equifolio.market;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDate;
import java.util.List;
import java.util.Optional;

@Repository
public interface MarketPriceRepository extends JpaRepository<MarketPrice, Long> {

    @Query("SELECT mp FROM MarketPrice mp WHERE mp.asset.ticker = :ticker ORDER BY mp.tradeDate DESC LIMIT 1")
    Optional<MarketPrice> findLatestPriceByTicker(@Param("ticker") String ticker);

    @Query(value = "SELECT DISTINCT ON (ticker) * FROM market_prices ORDER BY ticker, trade_date DESC", nativeQuery = true)
    List<MarketPrice> findAllLatestPrices();

    @Query(value = """
        SELECT a.ticker AS ticker,a.name AS name,a.asset_class AS "assetClass",
          q.price AS price,q.trade_date AS "tradeDate",q.updated_at AS "updatedAt",
          q.previous_price AS "previousPrice"
        FROM assets a JOIN LATERAL (
          SELECT p.price,p.trade_date,p.updated_at,
            (SELECT prev.price FROM market_prices prev
             WHERE prev.ticker=a.ticker AND prev.trade_date<p.trade_date
             ORDER BY prev.trade_date DESC LIMIT 1) AS previous_price
          FROM market_prices p WHERE p.ticker=a.ticker ORDER BY p.trade_date DESC LIMIT 1
        ) q ON true ORDER BY a.ticker
        """, nativeQuery = true)
    List<MarketQuoteView> findLatestQuotes();

    Optional<MarketPrice> findByAsset_TickerAndTradeDate(String ticker, LocalDate tradeDate);

    @Query("SELECT MAX(mp.tradeDate) FROM MarketPrice mp WHERE mp.asset.ticker = :ticker")
    Optional<LocalDate> findMaxTradeDateByTicker(@Param("ticker") String ticker);

    List<MarketPrice> findByAsset_TickerOrderByTradeDateAsc(String ticker);
}
