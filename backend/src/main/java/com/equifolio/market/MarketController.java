package com.equifolio.market;

import com.equifolio.common.ApiResponse;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.util.List;
import java.util.Map;

@RestController
@RequestMapping("/api/v1/market")
public class MarketController {

    private final MarketService marketService;
    private final ExternalMarketSyncService externalMarketSyncService;

    public MarketController(MarketService marketService, ExternalMarketSyncService externalMarketSyncService) {
        this.marketService = marketService;
        this.externalMarketSyncService = externalMarketSyncService;
    }

    @GetMapping("/gold-prices")
    public ResponseEntity<ApiResponse<List<GoldPriceDTO>>> getGoldPrices() {
        return ResponseEntity.ok(ApiResponse.success(externalMarketSyncService.getLatestGoldPrices()));
    }

    @GetMapping("/bank-rates")
    public ResponseEntity<ApiResponse<List<BankComparisonDTO>>> getBankRates() {
        return ResponseEntity.ok(ApiResponse.success(externalMarketSyncService.getBankComparison()));
    }

    @GetMapping("/risk-free-rate")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getRiskFreeRate() {
        return ResponseEntity.ok(ApiResponse.success(Map.of(
                "indicatorCode", "RF_INTERBANK_RATE",
                "indicatorName", "Lãi suất phi rủi ro (SBV Interbank Rate)",
                "rate", externalMarketSyncService.getRiskFreeRate(),
                "unit", "%"
        )));
    }

    @GetMapping("/assets")
    public ResponseEntity<ApiResponse<List<Asset>>> getAssets() {
        return ResponseEntity.ok(ApiResponse.success(marketService.getAllAssets()));
    }

    @GetMapping("/prices")
    public ResponseEntity<ApiResponse<List<MarketPriceDto>>> getLatestPrices() {
        return ResponseEntity.ok(ApiResponse.success(marketService.getLatestMarketPriceDtos()));
    }

    @GetMapping("/vnindex")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getVNIndex() {
        return ResponseEntity.ok(ApiResponse.success(marketService.getVNIndexSummary()));
    }

    @GetMapping("/quote")
    public ResponseEntity<ApiResponse<Map<String, Object>>> getQuote(@RequestParam String ticker) {
        Map<String, Object> quote = marketService.getLiveQuote(ticker);
        if (quote == null || quote.isEmpty()) {
            return ResponseEntity.badRequest().body(ApiResponse.error("Không tìm thấy dữ liệu khớp lệnh cho mã " + ticker.toUpperCase()));
        }
        return ResponseEntity.ok(ApiResponse.success(quote));
    }

}
