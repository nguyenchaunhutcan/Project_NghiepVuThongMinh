package com.equifolio.forecast;
import java.time.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.junit.jupiter.api.Test;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import static org.junit.jupiter.api.Assertions.*;
class ForecastCircuitBreakerTest {
 static class Time extends Clock { Instant now=Instant.parse("2026-10-26T00:00:00Z");public ZoneId getZone(){return ZoneOffset.UTC;}public Clock withZone(ZoneId zone){return this;}public Instant instant(){return now;} }
 @Test void opensAfterThreeFailuresAndRecoversAfterCooldown(){
  var time=new Time();var b=new ForecastCircuitBreaker(time,3,Duration.ofSeconds(30));AtomicInteger calls=new AtomicInteger();
  for(int i=0;i<3;i++)assertThrows(ResponseStatusException.class,()->b.call(()->{calls.incrementAndGet();throw new IllegalStateException();}));
  assertEquals(503,assertThrows(ResponseStatusException.class,()->b.call(()->{calls.incrementAndGet();return "bad";})).getStatusCode().value());assertEquals(3,calls.get());
  time.now=time.now.plusSeconds(31);assertEquals("ok",b.call(()->"ok"));assertEquals("again",b.call(()->"again"));
 }
 @Test void badInputDoesNotTripBreaker(){
  var b=new ForecastCircuitBreaker();for(int i=0;i<6;i++)assertEquals(422,assertThrows(ResponseStatusException.class,()->b.call(()->{throw new ResponseStatusException(HttpStatus.UNPROCESSABLE_ENTITY);})).getStatusCode().value());assertEquals(1,b.call(()->1));
 }
 @Test void onlyOneHalfOpenProbeIsAdmitted()throws Exception{
  var time=new Time();var b=new ForecastCircuitBreaker(time,1,Duration.ofSeconds(30));assertThrows(ResponseStatusException.class,()->b.call(()->{throw new IllegalStateException();}));time.now=time.now.plusSeconds(31);
  var started=new CountDownLatch(1);var release=new CountDownLatch(1);var pool=Executors.newSingleThreadExecutor();
  try{var probe=pool.submit(()->b.call(()->{started.countDown();try{release.await(3,TimeUnit.SECONDS);}catch(InterruptedException e){throw new IllegalStateException(e);}return 1;}));assertTrue(started.await(3,TimeUnit.SECONDS));assertThrows(ResponseStatusException.class,()->b.call(()->2));release.countDown();assertEquals(1,probe.get(3,TimeUnit.SECONDS));assertEquals(3,b.call(()->3));}finally{release.countDown();pool.shutdownNow();}
 }
}
