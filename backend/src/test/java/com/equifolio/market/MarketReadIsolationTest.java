package com.equifolio.market;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.http.HttpClient;
import org.junit.jupiter.api.Test;
import org.springframework.test.util.ReflectionTestUtils;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class MarketReadIsolationTest {
    @Test void readingEmptyIndexCacheDoesNotTriggerNetworkOrWrites() {
        var assets = mock(AssetRepository.class);
        var prices = mock(MarketPriceRepository.class);
        var http = mock(HttpClient.class);
        var service = new DnseMarketDataService(assets, prices, new ObjectMapper());
        ReflectionTestUtils.setField(service, "httpClient", http);
        assertTrue(service.getVNIndexSummary().isEmpty());
        verifyNoInteractions(assets, prices, http);
    }
}
