package com.equifolio.market;
import org.junit.jupiter.api.Test;
import java.math.BigDecimal;
import java.util.List;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class LatestMarketQuotesTest {
 @Test void changeUsesLatestTwoClosesWithoutFetchingAllHistory(){
  var repository=mock(MarketPriceRepository.class);var q=mock(MarketQuoteView.class);
  when(q.getTicker()).thenReturn("FPT");when(q.getPrice()).thenReturn(new BigDecimal("56000"));when(q.getPreviousPrice()).thenReturn(new BigDecimal("57000"));when(repository.findLatestQuotes()).thenReturn(List.of(q));
  var result=new MarketService(mock(AssetRepository.class),repository,mock(DnseMarketDataService.class)).getLatestMarketPriceDtos();assertEquals(-1000,result.getFirst().changeValue());assertEquals(-1.75,result.getFirst().changeRatio());verify(repository).findLatestQuotes();verifyNoMoreInteractions(repository);
 }
 @Test void singleObservationPreservesZeroChangeConvention(){
  var repository=mock(MarketPriceRepository.class);var q=mock(MarketQuoteView.class);when(q.getPrice()).thenReturn(BigDecimal.ONE);when(repository.findLatestQuotes()).thenReturn(List.of(q));
  var result=new MarketService(mock(AssetRepository.class),repository,mock(DnseMarketDataService.class)).getLatestMarketPriceDtos();assertEquals(0,result.getFirst().changeRatio());
 }
}
