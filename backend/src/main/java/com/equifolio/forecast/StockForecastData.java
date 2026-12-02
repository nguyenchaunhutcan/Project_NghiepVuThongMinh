package com.equifolio.forecast;

import com.fasterxml.jackson.databind.*;
import java.net.URI;
import java.net.http.*;
import java.io.InputStream;
import java.time.*;
import java.util.*;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import static com.equifolio.forecast.UniversalStockFeatures.*;

/** Bounded, shared, on-demand DNSE history cache; completely independent of financial assets. */
@Service
public class StockForecastData {
 private final JdbcTemplate jdbc;private final ObjectMapper mapper;private final TransactionTemplate transaction;private final Clock clock;
 private final HttpClient client=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(5)).build();
 private final ForecastCircuitBreaker providerBreaker=new ForecastCircuitBreaker();
 private final LinkedHashMap<String,Cached> cache=new LinkedHashMap<>(128,.75f,true);
 private record Cached(Instant expires,List<Bar> bars,boolean missing){}
 @org.springframework.beans.factory.annotation.Autowired
 public StockForecastData(JdbcTemplate jdbc,ObjectMapper mapper,PlatformTransactionManager manager){this(jdbc,mapper,manager,Clock.systemUTC());}
 StockForecastData(JdbcTemplate jdbc,ObjectMapper mapper,PlatformTransactionManager manager,Clock clock){this.jdbc=jdbc;this.mapper=mapper;this.transaction=new TransactionTemplate(manager);this.clock=clock;}
 public Input input(String ticker){
  var now=ZonedDateTime.now(clock).withZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"));
  LocalDate cutoff=now.toLocalTime().isBefore(LocalTime.of(15,30))?now.toLocalDate().minusDays(1):now.toLocalDate();
  return build(history(ticker,cutoff),history("VNINDEX",cutoff),history("VN30",cutoff),cutoff,now.toLocalDate());
 }
 // One acquisition at a time also coalesces simultaneous three-model requests, and bounds provider load.
 synchronized List<Bar> history(String symbol,LocalDate cutoff){
  Instant now=clock.instant();String key=symbol+":"+cutoff;Cached hit=cache.get(key);
  if(hit!=null&&now.isBefore(hit.expires())){if(hit.missing())throw missing();return hit.bars();}
  List<Bar> bars=jdbc.query("SELECT trade_date,close_price,volume FROM stock_forecast_bars WHERE symbol=? AND trade_date>=? AND trade_date<=? ORDER BY trade_date",(rs,n)->new Bar(rs.getDate(1).toLocalDate(),rs.getDouble(2),rs.getDouble(3)),symbol,cutoff.minusDays(800),cutoff);
  List<Instant> fetched=jdbc.query("SELECT fetched_at FROM stock_forecast_fetch_state WHERE symbol=?",(rs,n)->rs.getTimestamp(1).toInstant(),symbol);
  boolean recent=!fetched.isEmpty()&&fetched.getFirst().isAfter(now.minusSeconds(900));
  if(!recent){
   List<Bar> fresh=providerBreaker.call(()->download(symbol,cutoff));
   if(fresh.isEmpty()){put(key,new Cached(now.plusSeconds(300),List.of(),true));throw missing();}
   transaction.executeWithoutResult(status->{
    jdbc.batchUpdate("INSERT INTO stock_forecast_bars(symbol,trade_date,close_price,volume) VALUES(?,?,?,?) ON CONFLICT(symbol,trade_date) DO UPDATE SET close_price=excluded.close_price,volume=excluded.volume",fresh,200,(ps,b)->{ps.setString(1,symbol);ps.setObject(2,b.date());ps.setDouble(3,b.close());ps.setDouble(4,b.volume());});
    jdbc.update("DELETE FROM stock_forecast_bars WHERE symbol=? AND trade_date<?",symbol,cutoff.minusDays(800));
    jdbc.update("INSERT INTO stock_forecast_fetch_state(symbol,fetched_at) VALUES(?,?) ON CONFLICT(symbol) DO UPDATE SET fetched_at=excluded.fetched_at",symbol,java.sql.Timestamp.from(now));
   });bars=fresh;
  }
  put(key,new Cached(now.plusSeconds(900),List.copyOf(bars),bars.isEmpty()));if(bars.isEmpty())throw missing();return bars;
 }
 private void put(String key,Cached value){cache.put(key,value);while(cache.size()>128)cache.remove(cache.keySet().iterator().next());}
 List<Bar> download(String symbol,LocalDate cutoff){
  String kind=Set.of("VNINDEX","VN30").contains(symbol)?"index":"stock";ZoneId zone=ZoneId.of("Asia/Ho_Chi_Minh");
  long start=cutoff.minusDays(800).atStartOfDay(zone).toEpochSecond(),end=cutoff.plusDays(1).atStartOfDay(zone).toEpochSecond()-1;
  URI uri=URI.create("https://services.entrade.com.vn/chart-api/v2/ohlcs/"+kind+"?symbol="+symbol+"&resolution=1D&from="+start+"&to="+end);
  try{
   var request=HttpRequest.newBuilder(uri).timeout(Duration.ofSeconds(12)).header("User-Agent","EquiFolio/1.0").GET().build();
   var response=client.send(request,HttpResponse.BodyHandlers.ofInputStream());
   try(InputStream body=response.body()){
    byte[] bytes=body.readNBytes(2_000_001);if(bytes.length>2_000_000)throw new IllegalStateException("History exceeds size limit");
    JsonNode payload=mapper.readTree(bytes);
    if((response.statusCode()==400||response.statusCode()==404)&&"invalid symbol".equalsIgnoreCase(payload.path("message").asText()))return List.of();
    if(response.statusCode()!=200)throw new IllegalStateException("History provider unavailable");
    return parse(payload,kind.equals("stock")?1000:1,cutoff);
   }
  }catch(InterruptedException e){Thread.currentThread().interrupt();throw new IllegalStateException("History interrupted",e);}
   catch(java.io.IOException e){throw new IllegalStateException("History unavailable",e);}
 }
 static List<Bar> parse(JsonNode json,int factor,LocalDate cutoff){
  if("no_data".equals(json.path("s").asText()))return List.of();
  var times=json.path("t");int n=times.size();
  if(!times.isArray()||n>2000)throw new IllegalStateException("Invalid provider arrays");
  for(String key:List.of("o","h","l","c","v"))if(!json.path(key).isArray()||json.path(key).size()!=n)throw new IllegalStateException("Invalid provider arrays");
  var byDate=new TreeMap<LocalDate,Bar>();
  for(int i=0;i<n;i++){
   if(!times.get(i).isIntegralNumber())throw new IllegalStateException("Invalid provider time");
   LocalDate d=Instant.ofEpochSecond(times.get(i).asLong()).atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate();
   if(d.isAfter(cutoff)||d.isBefore(cutoff.minusDays(800))||d.getDayOfWeek().getValue()>5)continue;
   double[] a=new double[5];for(int j=0;j<5;j++){JsonNode value=json.path(List.of("o","h","l","c","v").get(j)).get(i);if(!value.isNumber())throw new IllegalStateException("Invalid provider number");a[j]=value.asDouble();if(!Double.isFinite(a[j]))throw new IllegalStateException("Nonfinite price");}
   if(Math.min(Math.min(a[0],a[1]),Math.min(a[2],a[3]))<=0||a[4]<0||a[1]<Math.max(a[0],a[3])||a[2]>Math.min(a[0],a[3])||a[1]<a[2])throw new IllegalStateException("Invalid provider OHLCV");
   Bar bar=new Bar(d,a[3]*factor,a[4]);if(byDate.putIfAbsent(d,bar)!=null)throw new IllegalStateException("Duplicate provider session");
  }
  return List.copyOf(byDate.values());
 }
 private static ResponseStatusException missing(){return new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Không tìm thấy lịch sử của mã này từ nguồn dữ liệu. Kiểm tra mã hoặc thử lại sau.");}
}
