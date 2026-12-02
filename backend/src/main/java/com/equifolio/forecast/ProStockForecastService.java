package com.equifolio.forecast;
import ai.onnxruntime.*;
import com.fasterxml.jackson.databind.*;
import jakarta.annotation.PostConstruct;
import jakarta.annotation.PreDestroy;
import java.security.MessageDigest;
import java.util.*;
import java.time.*;
import org.springframework.core.io.ClassPathResource;
import org.springframework.stereotype.Service;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@Service
public class ProStockForecastService {
 private final ObjectMapper mapper;private final StockForecastData data;
 private JsonNode contract;private final Map<String,OrtSession> sessions=new HashMap<>();
 private final Map<String,ForecastCircuitBreaker> breakers=new java.util.concurrent.ConcurrentHashMap<>();
 private final LinkedHashMap<String,CachedForecast> cache=new LinkedHashMap<>(512,.75f,true);
 private record CachedForecast(Instant expires,Forecast value){}
 public ProStockForecastService(ObjectMapper mapper,StockForecastData data){this.mapper=mapper;this.data=data;}
 private byte[] resource(String name)throws Exception{return readResource(name);}
 private byte[] readResource(String name)throws Exception{try(var in=new ClassPathResource("stock-forecast-universal/"+name).getInputStream()){return in.readAllBytes();}}
 private String hash(byte[] bytes)throws Exception{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(bytes));}
 @PostConstruct public void init(){
  try{
   contract=mapper.readTree(resource("contract.json"));
   if(!mapper.convertValue(contract.path("features"),List.class).equals(UniversalStockFeatures.NAMES))throw new IllegalStateException("Feature contract mismatch");
   for(var model:contract.path("models")){
    byte[] raw=resource(model.path("file").asText());if(!hash(raw).equals(model.path("sha256").asText()))throw new IllegalStateException("Model checksum mismatch");
    try(var options=new OrtSession.SessionOptions()){
     options.setIntraOpNumThreads(1);options.setInterOpNumThreads(1);sessions.put(model.path("id").asText(),OrtEnvironment.getEnvironment().createSession(raw,options));
    }
   }
   if(sessions.size()!=3)throw new IllegalStateException("Incomplete model bundle");
  }catch(Exception ex){sessions.values().forEach(s->{try{s.close();}catch(Exception ignored){}});sessions.clear();org.slf4j.LoggerFactory.getLogger(getClass()).warn("Universal forecast bundle unavailable: {}",ex.getClass().getSimpleName());}
 }
 @PreDestroy public void close(){sessions.values().forEach(s->{try{s.close();}catch(Exception ignored){}});}
 public record Model(String id,String name,String horizon,boolean available,JsonNode evaluation,String dataMode,String asOf){}
 public List<Model> models(){
  var result=new ArrayList<Model>();
  for(String id:List.of("logistic","catboost","rbf")){
   JsonNode meta=metadata(id);result.add(new Model(id,id.equals("logistic")?"Logistic":id.equals("catboost")?"CatBoost":"RBF xấp xỉ","20 phiên",sessions.containsKey(id),meta==null?null:meta.path("evaluation"),"Lịch sử DNSE cập nhật theo mã; tối thiểu 61 phiên hợp lệ",null));
  }
  return result;
 }
 private JsonNode metadata(String id){if(contract!=null)for(var m:contract.path("models"))if(id.equals(m.path("id").asText()))return m;return null;}
 public record Forecast(String ticker,String modelId,String modelName,String direction,double upScore,int horizonSessions,String asOf,String trainedThrough,String modelVersion,JsonNode evaluation,String dataSource,String notice,String coverage,int historySessions){}
 public Forecast forecast(String id,String input){
  if(!Set.of("logistic","catboost","rbf").contains(id))throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Model không tồn tại.");
  if(input==null||!input.matches("[A-Za-z][A-Za-z0-9]{2,7}"))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Mã chứng khoán không hợp lệ.");
  String ticker=input.toUpperCase(Locale.ROOT);
  if(Set.of("VNINDEX","VN30").contains(ticker))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Chọn mã cổ phiếu; đây là model dự báo từng mã.");
  if(!sessions.containsKey(id))throw new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Model chưa sẵn sàng.");
  var row=data.input(ticker);JsonNode meta=metadata(id);
  String key=id+":"+ticker+":"+row.asOf()+":"+meta.path("version").asText()+":"+Arrays.toString(row.features());
  synchronized(cache){var hit=cache.get(key);if(hit!=null&&Instant.now().isBefore(hit.expires()))return hit.value();}
  double score=breakers.computeIfAbsent(id,k->new ForecastCircuitBreaker()).call(()->infer(sessions.get(id),new float[][]{row.features()}));
  boolean trained=false;for(var t:meta.path("trainingTickers"))if(ticker.equals(t.asText()))trained=true;
  String coverage=trained?"TRAINING_UNIVERSE":"UNSEEN_SYMBOL";
  String notice=(trained?"Mã thuộc tập huấn luyện; chỉ số kiểm định là của nhóm, không phải độ chính xác riêng mã này.":"Mã ngoài tập huấn luyện; chất lượng riêng mã này chưa được xác nhận.")+" Điểm model chưa được hiệu chuẩn thành xác suất. Dự báo tham khảo, không phải khuyến nghị đầu tư.";
  Forecast result=new Forecast(ticker,id,id.equals("logistic")?"Logistic":id.equals("catboost")?"CatBoost":"RBF xấp xỉ",score>=.55?"UP":score<=.45?"DOWN":"UNCLEAR",score,20,row.asOf().toString(),meta.path("trainedThrough").asText(),meta.path("version").asText(),meta.path("evaluation"),"DNSE đóng phiên; lịch sử theo mã, không dùng snapshot cố định",notice,coverage,row.historySessions());
  synchronized(cache){cache.put(key,new CachedForecast(Instant.now().plusSeconds(900),result));while(cache.size()>512)cache.remove(cache.keySet().iterator().next());}
  return result;
 }
 private double infer(OrtSession session,float[][] input){
  try(var tensor=OnnxTensor.createTensor(OrtEnvironment.getEnvironment(),input);var output=session.run(Map.of(session.getInputNames().iterator().next(),tensor))){
   double score=((float[][])output.get(0).getValue())[0][1];if(!Double.isFinite(score)||score<0||score>1)throw new IllegalStateException("Invalid score");return score;
  }catch(Exception ex){throw new IllegalStateException("Inference failed",ex);}
 }
}
