package com.equifolio.forecast;
import com.fasterxml.jackson.databind.*;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import static org.mockito.Mockito.*;
import static org.junit.jupiter.api.Assertions.*;
class ProStockForecastServiceTest {
 @Test void exportedModelsMatchPythonForAllSupportedTickers()throws Exception{
  var json=new ObjectMapper();var fixtures=json.readTree(new ClassPathResource("stock-forecast-universal/parity.json").getInputStream());
  var data=mock(StockForecastData.class);var service=new ProStockForecastService(json,data);service.init();
  try{assertEquals(3,service.models().stream().filter(ProStockForecastService.Model::available).count());
   for(var fixture:fixtures){if(!fixture.path("features").isArray())continue;
    String ticker=fixture.path("ticker").asText();float[] features=new float[32];for(int i=0;i<32;i++)features[i]=(float)fixture.path("features").get(i).asDouble();
    when(data.input(ticker)).thenReturn(new UniversalStockFeatures.Input(features,LocalDate.parse("2026-10-26"),300));
    for(String model:new String[]{"logistic","catboost","rbf"}){var f=service.forecast(model,ticker);assertEquals(fixture.path("scores").path(model).asDouble(),f.upScore(),1e-5);assertEquals("2026-10-26",f.asOf());assertEquals("TRAINING_UNIVERSE",f.coverage());}
   }
  }finally{service.close();}
 }
 @Test void staleSnapshotAndInvalidModelFailClosed(){
  var data=mock(StockForecastData.class);var service=new ProStockForecastService(new ObjectMapper(),data);service.init();
  try{when(data.input("FPT")).thenThrow(new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Stale history"));assertEquals(422,assertThrows(ResponseStatusException.class,()->service.forecast("rbf","FPT")).getStatusCode().value());assertEquals(404,assertThrows(ResponseStatusException.class,()->service.forecast("other","FPT")).getStatusCode().value());assertEquals(400,assertThrows(ResponseStatusException.class,()->service.forecast("rbf","../x")).getStatusCode().value());}finally{service.close();}
 }
 @Test void unseenSymbolUsesDynamicFeaturesInsteadOfAWhitelist(){
  var data=mock(StockForecastData.class);var service=new ProStockForecastService(new ObjectMapper(),data);service.init();
  float[] features=new float[32];features[17]=.5f;
  when(data.input("ABC")).thenReturn(new UniversalStockFeatures.Input(features,LocalDate.parse("2026-10-26"),61));
  try{for(String model:List.of("logistic","catboost","rbf")){var result=service.forecast(model,"abc");assertEquals("UNSEEN_SYMBOL",result.coverage());assertTrue(result.upScore()>=0&&result.upScore()<=1);assertEquals(result,service.forecast(model,"ABC"));}}finally{service.close();}
 }
}
