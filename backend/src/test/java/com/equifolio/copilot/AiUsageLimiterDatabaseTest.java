package com.equifolio.copilot;

import com.equifolio.auth.RateLimitExceededException;
import com.equifolio.subscription.SubscriptionService;
import java.nio.file.*;
import java.time.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.*;
import org.springframework.transaction.support.TransactionTemplate;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

@EnabledIfEnvironmentVariable(named="EQUIFOLIO_RATE_TEST_URL",matches="jdbc:postgresql:.*")
class AiUsageLimiterDatabaseTest {
 static JdbcTemplate db;static TransactionTemplate tx;
 static class Time extends Clock { final AtomicLong value=new AtomicLong(Instant.parse("2026-10-27T01:00:00Z").toEpochMilli());public ZoneId getZone(){return ZoneOffset.UTC;}public Clock withZone(ZoneId zone){return this;}public Instant instant(){return Instant.ofEpochMilli(value.get());} }
 @BeforeAll static void setup()throws Exception{
  var source=new DriverManagerDataSource(System.getenv("EQUIFOLIO_RATE_TEST_URL"),System.getenv("DB_USER"),System.getenv("DB_PASSWORD"));
  db=new JdbcTemplate(source);tx=new TransactionTemplate(new DataSourceTransactionManager(source));
  db.execute("CREATE TABLE users(id BIGINT PRIMARY KEY)");db.update("INSERT INTO users VALUES(1),(2),(3),(4)");
  db.execute(Files.readString(Path.of("src/main/resources/db/migration/V22__persistent_ai_usage_limits.sql")));
 }
 AiUsageLimiter service(Time time,AtomicBoolean pro){
  var plans=mock(SubscriptionService.class);when(plans.access(anyLong())).thenAnswer(call->new SubscriptionService.Access(call.getArgument(0),"USER",pro.get()?"PRO":"FREE",pro.get(),null,false,"FREE",true,true));
  return new AiUsageLimiter(db,plans,time);
 }
 void consume(AiUsageLimiter limiter,long id){tx.executeWithoutResult(s->limiter.consume(id));}
 @Test void sixthCallIsRejectedUntilOldestCallLeavesRollingMinute(){
  var time=new Time();var limiter=service(time,new AtomicBoolean());
  for(int i=0;i<5;i++)consume(limiter,1);
  assertThrows(RateLimitExceededException.class,()->consume(limiter,1));
  time.value.addAndGet(59_999);assertThrows(RateLimitExceededException.class,()->consume(limiter,1));
  time.value.incrementAndGet();assertDoesNotThrow(()->consume(limiter,1));
  assertEquals(6,db.queryForObject("SELECT day_count FROM ai_usage_limits WHERE user_id=1",Integer.class));
 }
 @Test void freeQuotaPersistsAcrossServiceRestartAndPlanChanges(){
  var time=new Time();var pro=new AtomicBoolean();var limiter=service(time,pro);
  for(int i=0;i<20;i++){consume(limiter,2);time.value.addAndGet(61_000);}
  var restarted=service(time,pro);
  assertThrows(RateLimitExceededException.class,()->consume(restarted,2));
  pro.set(true);assertDoesNotThrow(()->consume(restarted,2));
  pro.set(false);assertThrows(RateLimitExceededException.class,()->consume(restarted,2));
  assertEquals(21,db.queryForObject("SELECT day_count FROM ai_usage_limits WHERE user_id=2",Integer.class));
 }
 @Test void midnightResetsDayButDoesNotResetRollingMinute(){
  var time=new Time();time.value.set(Instant.parse("2026-10-27T16:59:50Z").toEpochMilli());var limiter=service(time,new AtomicBoolean());
  for(int i=0;i<5;i++)consume(limiter,3);
  time.value.addAndGet(20_000);assertThrows(RateLimitExceededException.class,()->consume(limiter,3));
  time.value.addAndGet(41_000);consume(limiter,3);
  assertEquals(1,db.queryForObject("SELECT day_count FROM ai_usage_limits WHERE user_id=3",Integer.class));
  assertEquals("2026-10-28",db.queryForObject("SELECT usage_day::text FROM ai_usage_limits WHERE user_id=3",String.class));
 }
 @Test void parallelRequestsCannotExceedFiveAndDoNotConsumeQuotaOnReject()throws Exception{
  var limiter=service(new Time(),new AtomicBoolean());var accepted=new AtomicInteger();var rejected=new AtomicInteger();var start=new CountDownLatch(1);
  try(var pool=Executors.newFixedThreadPool(8)){
   var tasks=new java.util.ArrayList<Future<?>>();
   for(int i=0;i<8;i++)tasks.add(pool.submit(()->{try{start.await();consume(limiter,4);accepted.incrementAndGet();}catch(RateLimitExceededException error){rejected.incrementAndGet();}catch(InterruptedException error){throw new RuntimeException(error);}}));
   start.countDown();for(var task:tasks)task.get(20,TimeUnit.SECONDS);
  }
  assertEquals(5,accepted.get());assertEquals(3,rejected.get());assertEquals(5,db.queryForObject("SELECT day_count FROM ai_usage_limits WHERE user_id=4",Integer.class));
 }
}
