package com.equifolio.auth;
import io.github.bucket4j.TimeMeter;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class ApiTokenBucketsTest {
 static class Time implements TimeMeter { AtomicLong now=new AtomicLong();public long currentTimeNanos(){return now.get();}public boolean isWallClockBased(){return false;} }
 @Test void accountCannotEvadeLimitByChangingIpAndRefillsWithoutSleeping(){
  var time=new Time();var buckets=new ApiTokenBuckets(600,120,60,2,30,10,60,15,time);
  buckets.check("ip1",7L,"GET","/api/v1/account/me");buckets.check("ip2",7L,"GET","/api/v1/market/assets");
  assertThrows(RateLimitExceededException.class,()->buckets.check("ip3",7L,"GET","/api/v1/account/me"));
  assertDoesNotThrow(()->buckets.check("ip3",8L,"GET","/api/v1/account/me"));
  time.now.addAndGet(1_000_000_000L);assertDoesNotThrow(()->buckets.check("ip1",7L,"GET","/api/v1/account/me"));
 }
 @Test void allApiPathsAndAnonymousClientsHaveLimits(){
  var buckets=new ApiTokenBuckets(60,2,240,60,30,10,60,15,new Time());
  buckets.check("ip",null,"GET","/api/v1/auth/me");buckets.check("ip",null,"GET","/api/not-a-route");
  assertThrows(RateLimitExceededException.class,()->buckets.check("ip",null,"GET","/api/v1/market/assets"));
  assertDoesNotThrow(()->buckets.check("other",null,"GET","/api/v1/market/assets"));
 }
 @Test void heavyEndpointsShareOneBudgetAndWritesUseAnAdditionalBudget(){
  var buckets=new ApiTokenBuckets(600,120,240,60,30,1,60,1,new Time());
  buckets.check("ip",9L,"GET","/api/v1/optimizer/rebalance-plan");
  assertThrows(RateLimitExceededException.class,()->buckets.check("ip",9L,"GET","/api/v1/stock-forecasts/model"));
  buckets.check("ip",9L,"POST","/api/v1/profile/risk-survey");
  assertThrows(RateLimitExceededException.class,()->buckets.check("ip",9L,"PUT","/api/v1/account/profile"));
 }
}
