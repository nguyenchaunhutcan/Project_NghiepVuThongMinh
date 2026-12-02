package com.equifolio.adminforecast;
import ai.onnxruntime.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import org.springframework.core.io.ClassPathResource;
import org.springframework.http.HttpStatus;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import java.time.*;
import java.util.*;
import java.security.MessageDigest;
/** Independent close-only model. Never calls or modifies market-regime models or creates orders. */
@Service
public class AdminStockForecastService {
 static final List<String> FEATURES=List.of("ret5","ret20","ret60","vol20","drawdown60","market20","relative20","ma20");
 private final JdbcTemplate jdbc; private final ObjectMapper mapper; private final Clock clock;
 private OrtSession session; private JsonNode contract; private JsonNode seed;
 @org.springframework.beans.factory.annotation.Autowired
 public AdminStockForecastService(JdbcTemplate jdbc,ObjectMapper mapper){this(jdbc,mapper,Clock.systemUTC());}
 AdminStockForecastService(JdbcTemplate jdbc,ObjectMapper mapper,Clock clock){this.jdbc=jdbc;this.mapper=mapper;this.clock=clock;}
 @PostConstruct public void init(){
  try(var model=new ClassPathResource("admin-stock-forecast/direction.onnx").getInputStream();
      var json=new ClassPathResource("admin-stock-forecast/contract.json").getInputStream();
      var options=new OrtSession.SessionOptions()){
   byte[] bytes=model.readAllBytes();contract=mapper.readTree(json);
   try(var history=new ClassPathResource("admin-stock-forecast/close-history.json").getInputStream()){
    byte[] seedBytes=history.readAllBytes();
    if(!HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(seedBytes)).equals(contract.path("seed_sha256").asText()))throw new IllegalStateException("History checksum mismatch");
    seed=mapper.readTree(seedBytes);
   }
   if(!mapper.convertValue(contract.get("features"),List.class).equals(FEATURES)
      || !HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes)).equals(contract.path("model_sha256").asText())) throw new IllegalStateException("Forecast contract mismatch");
   options.setIntraOpNumThreads(1);options.setInterOpNumThreads(1);
   session=OrtEnvironment.getEnvironment().createSession(bytes,options);
  }catch(Exception ex){session=null;org.slf4j.LoggerFactory.getLogger(getClass()).warn("Admin stock forecast model unavailable: {}",ex.getClass().getSimpleName());}
 }
 @PreDestroy public void close() throws OrtException {if(session!=null)session.close();}
 record Bar(LocalDate date,Double close,double market){}
 public record Forecast(String ticker,String direction,double upScore,int horizonSessions,String asOf,
   String modelVersion,String trainedThrough,JsonNode evaluation,String dataSource,String notice){}
 public Forecast forecast(String input){
  if(input==null || !input.matches("[A-Za-z0-9]{2,12}")) throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Mã chứng khoán không hợp lệ.");
  String ticker=input.toUpperCase(Locale.ROOT);
  if(session==null) throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Chưa có model dự báo từng mã.");
  boolean supported=false;for(var item:contract.path("tickers"))if(item.asText().equals(ticker))supported=true;
  if(!supported)throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Mã này chưa nằm trong phạm vi model.");
  var now=ZonedDateTime.now(clock).withZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"));
  LocalDate cutoff=now.toLocalTime().isBefore(LocalTime.of(15,30))?now.toLocalDate().minusDays(1):now.toLocalDate();
  var combined=new TreeMap<LocalDate,Bar>();
  var dates=seed.path("dates");var values=seed.path("closes").path(ticker);var marketValues=seed.path("market_closes");
  for(int i=0;i<dates.size();i++){
   LocalDate day=LocalDate.parse(dates.get(i).asText());
   if(!day.isAfter(cutoff))combined.put(day,new Bar(day,values.path(i).isNumber()?values.get(i).asDouble():null,marketValues.get(i).asDouble()));
  }
  LocalDate seedEnd=LocalDate.parse(dates.get(dates.size()-1).asText());
  List<Bar> updates=jdbc.query("""
   SELECT i.trade_date,m.price,i.price AS market_price FROM market_prices i
   LEFT JOIN market_prices m ON m.trade_date=i.trade_date AND m.ticker=?
   WHERE i.ticker='VNINDEX' AND i.trade_date>? AND i.trade_date<=?
   AND EXTRACT(ISODOW FROM i.trade_date)<=5 ORDER BY i.trade_date DESC LIMIT 61
   """,(rs,n)->new Bar(rs.getDate(1).toLocalDate(),rs.getBigDecimal(2)==null?null:rs.getBigDecimal(2).doubleValue(),rs.getDouble(3)),ticker,seedEnd,cutoff);
  for(var b:updates)combined.put(b.date(),b);
  while(combined.size()>61)combined.pollFirstEntry();
  List<Bar> bars=new ArrayList<>(combined.values());
  if(bars.size()!=61 || bars.getLast().date().isBefore(now.toLocalDate().minusDays(7)))
   throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Dữ liệu chưa đủ hoặc đã cũ. Chưa thể dự báo mã này.");
  double[] close=new double[61],market=new double[61];
  for(int i=0;i<61;i++){
   Bar b=bars.get(i);if(b.close()==null || !(b.close()>0) || !(b.market()>0) || !Double.isFinite(b.close()) || !Double.isFinite(b.market()))
    throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Thiếu giá đóng cửa hợp lệ. Chưa thể dự báo mã này.");
   close[i]=b.close();market[i]=b.market();
   if(i>0 && Math.abs(close[i]/close[i-1]-1)>.2)
    throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY,"Dữ liệu có biến động bất thường cần kiểm tra trước khi dự báo.");
  }
  float[] features=features(close,market);
  try(var tensor=OnnxTensor.createTensor(OrtEnvironment.getEnvironment(),new float[][]{features});
      var result=session.run(Map.of("features",tensor))){
   float[][] probabilities=(float[][])result.get(1).getValue();double score=probabilities[0][1];
   if(!Double.isFinite(score) || score<0 || score>1)throw new IllegalStateException("Invalid output");
   return new Forecast(ticker,score>=.55?"UP":score<=.45?"DOWN":"UNCLEAR",score,20,bars.getLast().date().toString(),
     contract.path("model_version").asText(),contract.path("data_through").asText(),contract.path("metrics"),"Snapshot đã xác minh đến "+seedEnd+"; các phiên mới từ market_prices",
     "Dự báo chỉ mang tính tham khảo, không phải khuyến nghị đầu tư. Điểm mô hình chưa được hiệu chuẩn thành độ tin cậy.");
  }catch(Exception ex){throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Chưa thể chạy dự báo. Vui lòng thử lại sau.");}
 }
 static float[] features(double[] c,double[] m){
  if(c.length!=61 || m.length!=61)throw new IllegalArgumentException("61 aligned closes required");
  double ret5=c[60]/c[55]-1,ret20=c[60]/c[40]-1,ret60=c[60]/c[0]-1,market20=m[60]/m[40]-1;
  double mean=0;for(int i=41;i<=60;i++)mean+=c[i]/c[i-1]-1;mean/=20;
  double variance=0;for(int i=41;i<=60;i++)variance+=Math.pow(c[i]/c[i-1]-1-mean,2);
  double max=0,average=0;for(int i=1;i<=60;i++)max=Math.max(max,c[i]);for(int i=41;i<=60;i++)average+=c[i];average/=20;
  return new float[]{(float)ret5,(float)ret20,(float)ret60,(float)Math.sqrt(variance/19),(float)(c[60]/max-1),(float)market20,(float)(ret20-market20),(float)(c[60]/average-1)};
 }
}
