package com.equifolio.forecast;
import com.fasterxml.jackson.databind.*;
import java.time.*;
import java.util.*;
import org.junit.jupiter.api.Test;
import org.springframework.core.io.ClassPathResource;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
import static com.equifolio.forecast.UniversalStockFeatures.*;
class UniversalStockFeaturesTest {
 @Test void all32FeaturesMatchPythonOnActualArchivedHistories()throws Exception{
  var fixtures=new ObjectMapper().readTree(new ClassPathResource("stock-forecast-universal/parity.json").getInputStream());
  for(var f:fixtures){var stock=new ArrayList<Bar>();var market=new ArrayList<Bar>();var vn30=new ArrayList<Bar>();
   for(var b:f.path("bars")){var d=LocalDate.parse(b.path("date").asText());stock.add(new Bar(d,b.path("close").asDouble(Double.NaN),b.path("volume").asDouble(0)));market.add(new Bar(d,b.path("market").asDouble(Double.NaN),b.path("marketVolume").asDouble(0)));vn30.add(new Bar(d,b.path("vn30").asDouble(Double.NaN),b.path("vn30Volume").asDouble(0)));}
   var day=market.getLast().date();
   if(!f.path("features").isArray()){assertThrows(ResponseStatusException.class,()->build(stock,market,vn30,day,day));continue;}
   var actual=build(stock,market,vn30,day,day).features();for(int i=0;i<32;i++)assertEquals(f.path("features").get(i).asDouble(),actual[i],1e-5,f.path("ticker").asText()+":"+NAMES.get(i));
  }
 }
 @Test void shortHistoryUsesExplicitLongFeatureMasksButRequires61AlignedSessions(){
  var market=bars(300);var stock=market.subList(210,300);var day=market.getLast().date();var input=build(stock,market,List.of(),day,day);
  assertEquals(90,input.historySessions());assertEquals(0,input.features()[28]);assertEquals(0,input.features()[29]);assertEquals(0,input.features()[30]);assertEquals(0,input.features()[31]);assertEquals(0,input.features()[10]);assertEquals(0,input.features()[13]);
  assertThrows(ResponseStatusException.class,()->build(stock.subList(30,90),market,List.of(),day,day));
 }
 @Test void gapsZeroVolumeCorporateActionJumpsAndStaleHistoryAreNotFilled(){
  var m=bars(100);var day=m.getLast().date();var s=new ArrayList<>(m);s.remove(80);var gap=s;assertThrows(ResponseStatusException.class,()->build(gap,m,m,day,day));
  s=new ArrayList<>(m);s.set(80,new Bar(m.get(80).date(),m.get(80).close(),0));var zero=s;assertThrows(ResponseStatusException.class,()->build(zero,m,m,day,day));
  s=new ArrayList<>(m);s.set(80,new Bar(m.get(80).date(),m.get(80).close()*2,10));var jump=s;assertThrows(ResponseStatusException.class,()->build(jump,m,m,day,day));
  assertThrows(ResponseStatusException.class,()->build(m,m,m,day,day.plusDays(8)));
 }
 private List<Bar> bars(int count){var a=new ArrayList<Bar>();LocalDate d=LocalDate.parse("2025-01-01");for(int i=0;i<count;){if(d.getDayOfWeek().getValue()<=5){a.add(new Bar(d,100+Math.sin(i*.3)+i*.1,1000));i++;}d=d.plusDays(1);}return a;}
}
