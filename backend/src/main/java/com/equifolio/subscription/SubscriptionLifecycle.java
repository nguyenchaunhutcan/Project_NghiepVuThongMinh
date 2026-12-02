package com.equifolio.subscription;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;
@Component
public class SubscriptionLifecycle implements ApplicationRunner {
 private final JdbcTemplate jdbc;private final SubscriptionService service;private final long adminId;
 public SubscriptionLifecycle(JdbcTemplate jdbc,SubscriptionService service,@Value("${ADMIN_FORECAST_USER_ID:0}") long adminId){this.jdbc=jdbc;this.service=service;this.adminId=adminId;}
 public void run(ApplicationArguments args){
  // Bootstrap only the previously pinned account when the installation has no administrators.
  if(adminId>0)jdbc.update("UPDATE users SET app_role='ADMIN',row_version=row_version+1 WHERE id=? AND username='admin' AND NOT EXISTS (SELECT 1 FROM users WHERE app_role='ADMIN')",adminId);
 }
 @Scheduled(fixedDelayString="${billing.renewal-check-ms:60000}") public void renew(){service.renewDue();}
}
