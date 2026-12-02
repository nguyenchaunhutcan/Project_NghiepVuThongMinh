package com.equifolio.forecast;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.time.LocalDate;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class StockForecastDataTest {
 @Test void validatesProviderBarsUnitsAndDoesNotInventMissingSessions()throws Exception{
  var j=new ObjectMapper().readTree("{\"t\":[1792717200],\"o\":[20],\"h\":[22],\"l\":[19],\"c\":[21],\"v\":[1000]}");
  var b=StockForecastData.parse(j,1000,LocalDate.parse("2026-10-26"));assertEquals(1,b.size());assertEquals(21000,b.getFirst().close());assertEquals(1000,b.getFirst().volume());
  assertTrue(StockForecastData.parse(new ObjectMapper().readTree("{\"s\":\"no_data\"}"),1000,LocalDate.now()).isEmpty());
  ((com.fasterxml.jackson.databind.node.ArrayNode)j.path("h")).set(0,new ObjectMapper().getNodeFactory().numberNode(18));assertThrows(IllegalStateException.class,()->StockForecastData.parse(j,1000,LocalDate.parse("2026-10-26")));
 }
}
