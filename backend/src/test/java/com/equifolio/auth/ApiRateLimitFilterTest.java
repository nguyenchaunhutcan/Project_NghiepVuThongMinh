package com.equifolio.auth;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import org.junit.jupiter.api.Test;
import org.springframework.mock.web.*;
import java.util.concurrent.atomic.AtomicInteger;
import static org.junit.jupiter.api.Assertions.*;
class ApiRateLimitFilterTest {
 @Test void unknownAndPublicApiShareBudgetAndReturnRetryAfterBeforeHandler()throws Exception{
  var buckets=new ApiTokenBuckets(1,2,240,60,30,10,60,15);
  var filter=new ApiRateLimitFilter(new RequestRateLimiter("",8,5,200),buckets,new ObjectMapper().registerModule(new JavaTimeModule()));
  var called=new AtomicInteger();
  for(String path:new String[]{"/api/v1/auth/me","/api/not-existing","/api/v1/market/assets"}){
   var request=new MockHttpServletRequest("GET",path);request.setRemoteAddr("127.0.0.1");
   var response=new MockHttpServletResponse();filter.doFilter(request,response,(r,s)->called.incrementAndGet());
   if(path.endsWith("assets")){assertEquals(429,response.getStatus());assertNotNull(response.getHeader("Retry-After"));assertEquals("no-store",response.getHeader("Cache-Control"));assertTrue(response.getContentAsString().contains("RATE_LIMITED"));}
  }
  assertEquals(2,called.get());
 }
}
