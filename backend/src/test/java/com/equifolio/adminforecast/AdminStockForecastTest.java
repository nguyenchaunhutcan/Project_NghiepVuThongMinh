package com.equifolio.adminforecast;
import org.junit.jupiter.api.Test;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import com.equifolio.auth.UserPrincipal;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.jdbc.core.JdbcTemplate;
import ai.onnxruntime.*;
import org.springframework.core.io.ClassPathResource;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
class AdminStockForecastTest {
 @Test void accessUsesStoredRoleInsteadOfDisplayIdentity(){
  var access=new AdminForecastAccess(4);
  assertFalse(access.allowed(null));assertFalse(access.allowed(auth(4,"admin")));
  assertFalse(access.allowed(auth(99,"admin")));
  var p=new UserPrincipal(7L,"renamed","test@example.test","unused","ADMIN");
  var admin=new UsernamePasswordAuthenticationToken(p,null,p.getAuthorities());
  assertTrue(access.allowed(admin));assertTrue(new AdminForecastAccess(0).allowed(admin));
 }
 private UsernamePasswordAuthenticationToken auth(long id,String username){var p=new UserPrincipal(id,username,"test@example.test","unused");return new UsernamePasswordAuthenticationToken(p,null,p.getAuthorities());}
 @Test void javaFeaturesHaveCorrectLookbacksAndSampleVariance(){
  double[] c=new double[61],m=new double[61];for(int i=0;i<61;i++){c[i]=100*Math.pow(1.01,i);m[i]=1000;}
  float[] f=AdminStockForecastService.features(c,m);
  assertEquals(Math.pow(1.01,5)-1,f[0],1e-6);assertEquals(Math.pow(1.01,20)-1,f[1],1e-6);assertEquals(Math.pow(1.01,60)-1,f[2],1e-6);
  assertEquals(0,f[3],1e-7);assertEquals(0,f[4],1e-7);assertEquals(0,f[5]);assertEquals(f[1],f[6]);
 }
 @Test void actualOnnxOutputMatchesPythonReference() throws Exception {
  var mapper=new ObjectMapper();var fixture=mapper.readTree(new ClassPathResource("admin-stock-forecast/parity.json").getInputStream());
  float[] features=mapper.convertValue(fixture.get("features"),float[].class);
  assertArrayEquals(features, AdminStockForecastService.features(mapper.convertValue(fixture.get("closes"),double[].class),mapper.convertValue(fixture.get("market_closes"),double[].class)),1e-6f);
  try(var options=new OrtSession.SessionOptions();var session=OrtEnvironment.getEnvironment().createSession(new ClassPathResource("admin-stock-forecast/direction.onnx").getInputStream().readAllBytes(),options);
      var input=OnnxTensor.createTensor(OrtEnvironment.getEnvironment(),new float[][]{features});var output=session.run(Map.of("features",input))){
   assertEquals(fixture.path("up_score").asDouble(),((float[][])output.get(1).getValue())[0][1],1e-5);
  }
 }
 @Test void verifiedHistoryAllowsForecastDespiteGapsInLegacyPriceTable(){
  var jdbc=mock(JdbcTemplate.class);var service=new AdminStockForecastService(jdbc,new ObjectMapper(),java.time.Clock.fixed(java.time.Instant.parse("2026-10-25T12:00:00Z"),java.time.ZoneOffset.UTC));service.init();
  try{var result=service.forecast("FPT");assertEquals("FPT",result.ticker());assertTrue(Double.isFinite(result.upScore()));assertEquals("2026-10-23",result.asOf());}
  finally{try{service.close();}catch(Exception ex){throw new RuntimeException(ex);}}
 }
 @Test void unsupportedTickerNeverQueriesDatabase(){
  var jdbc=mock(JdbcTemplate.class);var service=new AdminStockForecastService(jdbc,new ObjectMapper());service.init();
  try{assertThrows(org.springframework.web.server.ResponseStatusException.class,()->service.forecast("FAKE"));verifyNoInteractions(jdbc);}
  finally{try{service.close();}catch(Exception ex){throw new RuntimeException(ex);}}
 }
}
