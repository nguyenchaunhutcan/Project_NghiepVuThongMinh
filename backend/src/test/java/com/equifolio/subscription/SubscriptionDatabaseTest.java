package com.equifolio.subscription;
import java.nio.charset.StandardCharsets;
import java.time.*;
import java.util.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.*;
import org.junit.jupiter.api.condition.EnabledIfEnvironmentVariable;
import org.springframework.core.io.ClassPathResource;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.datasource.DriverManagerDataSource;
import org.springframework.jdbc.datasource.DataSourceTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
@EnabledIfEnvironmentVariable(named="SUBSCRIPTION_TEST_DB_URL",matches=".+")
class SubscriptionDatabaseTest {
 JdbcTemplate jdbc;TransactionTemplate tx;SubscriptionService service;
 final Instant now=Instant.parse("2026-10-26T08:00:00Z");
 @BeforeEach void setup()throws Exception{
  assertEquals("jdbc:postgresql://equifolio-pro-test-db:5432/subscription_test",System.getenv("SUBSCRIPTION_TEST_DB_URL"),"Destructive fixture setup is restricted to the disposable test database");
  var ds=new DriverManagerDataSource(System.getenv("SUBSCRIPTION_TEST_DB_URL"),"postgres","demo-test-password");jdbc=new JdbcTemplate(ds);tx=new TransactionTemplate(new DataSourceTransactionManager(ds));
  jdbc.execute("DROP TABLE IF EXISTS demo_billing_events,subscriptions,users CASCADE");jdbc.execute("CREATE TABLE users(id BIGINT PRIMARY KEY,username TEXT,email TEXT,row_version BIGINT NOT NULL DEFAULT 0)");
  jdbc.execute(new String(new ClassPathResource("db/migration/V17__roles_and_demo_subscriptions.sql").getInputStream().readAllBytes(),StandardCharsets.UTF_8));
  jdbc.update("INSERT INTO users(id,username,email,app_role) VALUES (1,'free','free@example.test','USER'),(2,'pro','pro@example.test','USER'),(4,'admin','admin@example.test','ADMIN')");
  service=new SubscriptionService(jdbc,true,Clock.fixed(now,ZoneOffset.UTC));
 }
 SubscriptionService.Access checkout(long user,UUID key,boolean success){return tx.execute(s->service.checkout(user,key,success));}
 @Test void checkoutRetriesGrantOnlyOnceAndRejectChangedPayload(){
  UUID key=UUID.randomUUID();var first=checkout(1,key,true);var second=checkout(1,key,true);
  assertEquals("PRO",first.plan());assertEquals(first.paidThrough(),second.paidThrough());assertEquals(now.plus(Duration.ofDays(30)),first.paidThrough());
  assertEquals(1,jdbc.queryForObject("SELECT count(*) FROM demo_billing_events WHERE user_id=1",Integer.class));
  assertThrows(ResponseStatusException.class,()->checkout(1,key,false));
 }
 @Test void concurrentCheckoutCannotDoubleExtend()throws Exception{
  UUID key=UUID.randomUUID();var pool=Executors.newFixedThreadPool(2);var start=new CountDownLatch(1);
  try{Callable<SubscriptionService.Access> action=()->{start.await();return checkout(1,key,true);};var a=pool.submit(action);var b=pool.submit(action);start.countDown();assertEquals(a.get(8,TimeUnit.SECONDS).paidThrough(),b.get(8,TimeUnit.SECONDS).paidThrough());assertEquals(now.plus(Duration.ofDays(30)),service.access(1).paidThrough());}finally{pool.shutdownNow();}
 }
 @Test void failedCheckoutAndExpiryDoNotGrantPro(){
  assertEquals("FREE",checkout(1,UUID.randomUUID(),false).plan());assertThrows(ResponseStatusException.class,()->service.requirePro(1));
  checkout(1,UUID.randomUUID(),true);jdbc.update("UPDATE subscriptions SET paid_through=? WHERE user_id=1",java.sql.Timestamp.from(now.minusSeconds(1)));assertFalse(service.access(1).canForecast());
 }
 @Test void canceledRenewalKeepsCurrentAccessUntilExpiry(){
  var before=checkout(1,UUID.randomUUID(),true);var after=tx.execute(s->service.settings(1,false,true));assertEquals(before.paidThrough(),after.paidThrough());assertTrue(after.canForecast());assertFalse(after.autoRenew());
  tx.execute(s->service.simulateRenewal(1,UUID.randomUUID()));assertEquals("FREE",service.access(1).plan());
 }
 @Test void reEnablingRenewalRestoresTheDueSchedulerState(){
  checkout(1,UUID.randomUUID(),true);tx.execute(s->service.settings(1,false,true));var restored=tx.execute(s->service.settings(1,true,true));assertTrue(restored.autoRenew());assertEquals("ACTIVE",restored.paymentStatus());
  jdbc.update("UPDATE subscriptions SET paid_through=? WHERE user_id=1",java.sql.Timestamp.from(now.minusSeconds(1)));tx.executeWithoutResult(s->service.renewDue());assertEquals("PRO",service.access(1).plan());
 }
 @Test void simulatedRenewalIsIdempotentAndFailureExpiresAccess(){
  checkout(1,UUID.randomUUID(),true);UUID key=UUID.randomUUID();var a=tx.execute(s->service.simulateRenewal(1,key));var b=tx.execute(s->service.simulateRenewal(1,key));assertEquals(a.paidThrough(),b.paidThrough());
  tx.execute(s->service.settings(1,true,false));var failed=tx.execute(s->service.simulateRenewal(1,UUID.randomUUID()));assertEquals("PAST_DUE",failed.paymentStatus());assertFalse(failed.canForecast());
 }
 @Test void automaticRenewalRunsOnceForDuePeriod(){
  checkout(1,UUID.randomUUID(),true);jdbc.update("UPDATE subscriptions SET paid_through=? WHERE user_id=1",java.sql.Timestamp.from(now.minusSeconds(1)));
  tx.executeWithoutResult(s->service.renewDue());var until=service.access(1).paidThrough();tx.executeWithoutResult(s->service.renewDue());assertEquals(until,service.access(1).paidThrough());assertTrue(until.isAfter(now));
 }
 @Test void roleAndPlanAreIndependentAndOnlyAdminCanManage(){
  checkout(2,UUID.randomUUID(),true);assertThrows(ResponseStatusException.class,()->service.users(2,""));assertThrows(ResponseStatusException.class,()->tx.execute(s->service.manage(2,1,"ADMIN",true)));
  var a=tx.execute(s->service.manage(4,1,"USER",true));assertEquals("USER",a.role());assertEquals("PRO",a.plan());assertEquals("FREE",service.access(4).plan());assertTrue(service.access(4).canForecast());
  var b=tx.execute(s->service.manage(4,1,"USER",true));assertEquals(a.paidThrough(),b.paidThrough());
  assertThrows(ResponseStatusException.class,()->tx.execute(s->service.manage(4,4,"USER",false)));
 }
 @Test void demoDisabledFailsClosedAndKeysAreUserBound(){
  var off=new SubscriptionService(jdbc,false,Clock.fixed(now,ZoneOffset.UTC));assertThrows(ResponseStatusException.class,()->tx.execute(s->off.checkout(1,UUID.randomUUID(),true)));
  UUID key=UUID.randomUUID();assertEquals("PRO",checkout(1,key,true).plan());assertEquals("PRO",checkout(2,key,true).plan());
 }
}
