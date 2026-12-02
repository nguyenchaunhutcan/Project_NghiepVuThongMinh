package com.equifolio.subscription;

import java.sql.Timestamp;
import java.time.*;
import java.util.*;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;

@Service
public class SubscriptionService {
    private final JdbcTemplate jdbc;
    private final boolean demoEnabled;
    private final Clock clock;
    @org.springframework.beans.factory.annotation.Autowired
    public SubscriptionService(JdbcTemplate jdbc, @Value("${billing.demo-enabled:false}") boolean demoEnabled) {
        this(jdbc, demoEnabled, Clock.systemUTC());
    }
    SubscriptionService(JdbcTemplate jdbc, boolean demoEnabled, Clock clock) {
        this.jdbc=jdbc; this.demoEnabled=demoEnabled; this.clock=clock;
    }
    public record Access(long userId, String role, String plan, boolean canForecast,
        Instant paidThrough, boolean autoRenew, String paymentStatus, boolean demoEnabled, boolean demoCardOk) {}
    public Access access(long id) {
        return jdbc.query("""
            SELECT u.id,u.app_role,s.paid_through,coalesce(s.auto_renew,false),
              coalesce(s.payment_status,'FREE'),coalesce(s.demo_card_ok,true)
            FROM users u LEFT JOIN subscriptions s ON s.user_id=u.id WHERE u.id=?
            """, (rs,n)-> {
                Instant until=rs.getTimestamp(3)==null?null:rs.getTimestamp(3).toInstant();
                boolean paid=until!=null && until.isAfter(clock.instant());
                String role=rs.getString(2);
                return new Access(id,role,paid?"PRO":"FREE","ADMIN".equals(role)||paid,
                    until,rs.getBoolean(4),rs.getString(5),demoEnabled,rs.getBoolean(6));
            },id).stream().findFirst().orElseThrow(()->new ResponseStatusException(HttpStatus.UNAUTHORIZED,"Tài khoản không còn tồn tại."));
    }
    public void requirePro(long id) {
        if (!access(id).canForecast()) throw new ResponseStatusException(HttpStatus.FORBIDDEN,"Tính năng dự báo từng mã dành cho gói Pro.");
    }
    public void requireAdmin(long id) {
        if (!"ADMIN".equals(access(id).role())) throw new ResponseStatusException(HttpStatus.FORBIDDEN,"Chỉ quản trị viên được thực hiện thao tác này.");
    }
    private void requireDemo() {
        if (!demoEnabled) throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Thanh toán giả lập chưa được bật.");
    }
    private void lockUser(long id) {
        if (jdbc.queryForList("SELECT id FROM users WHERE id=? FOR UPDATE",id).isEmpty())
            throw new ResponseStatusException(HttpStatus.NOT_FOUND,"Không tìm thấy tài khoản.");
        jdbc.update("INSERT INTO subscriptions(user_id) VALUES (?) ON CONFLICT DO NOTHING",id);
    }
    @Transactional
    public Access checkout(long id, UUID requestId, boolean success) {
        requireDemo(); lockUser(id);
        int inserted=jdbc.update("INSERT INTO demo_billing_events(user_id,request_id,outcome) VALUES (?,?,?) ON CONFLICT DO NOTHING",id,requestId.toString(),success?"SUCCESS":"FAILED");
        if(inserted==0){
            String previous=jdbc.queryForObject("SELECT outcome FROM demo_billing_events WHERE user_id=? AND request_id=?",String.class,id,requestId.toString());
            if(!Objects.equals(previous,success?"SUCCESS":"FAILED"))throw new ResponseStatusException(HttpStatus.CONFLICT,"Idempotency-Key đã dùng cho nội dung khác.");
            return access(id);
        }
        if(success) {
            var current=access(id); Instant now=clock.instant();
            Instant start=current.paidThrough()!=null && current.paidThrough().isAfter(now)?current.paidThrough():now;
            jdbc.update("UPDATE subscriptions SET paid_through=?,auto_renew=true,demo_card_ok=true,payment_status='ACTIVE',updated_at=? WHERE user_id=?",Timestamp.from(start.plus(Duration.ofDays(30))),Timestamp.from(now),id);
        }
        return access(id);
    }
    @Transactional
    public Access settings(long id, boolean autoRenew, boolean cardOk) {
        requireDemo();lockUser(id);
        if(autoRenew && access(id).paidThrough()==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Cần hoàn tất nâng cấp giả lập trước.");
        jdbc.update("UPDATE subscriptions SET auto_renew=?,demo_card_ok=?,payment_status=CASE WHEN ? THEN CASE WHEN paid_through>? THEN 'ACTIVE' ELSE payment_status END ELSE 'CANCELED' END,updated_at=? WHERE user_id=?",autoRenew,cardOk,autoRenew,Timestamp.from(clock.instant()),Timestamp.from(clock.instant()),id);
        return access(id);
    }
    @Transactional
    public Access simulateRenewal(long id, UUID requestId) {
        requireDemo();lockUser(id);
        int inserted=jdbc.update("INSERT INTO demo_billing_events(user_id,request_id,outcome) VALUES (?,?,'SUCCESS') ON CONFLICT DO NOTHING",id,"simulate:"+requestId);
        if(inserted==0)return access(id);
        Access current=access(id);
        if(current.paidThrough()==null)throw new ResponseStatusException(HttpStatus.CONFLICT,"Chưa có gói để mô phỏng gia hạn.");
        Instant now=clock.instant();
        // Explicit demo action ends the current simulated period, then exercises the same renewal transition.
        jdbc.update("UPDATE subscriptions SET paid_through=? WHERE user_id=?",Timestamp.from(now),id);
        renewLocked(id,now,"renew-demo:"+requestId);return access(id);
    }
    private void renewLocked(long id, Instant now, String eventKey) {
        Access a=access(id);
        if(!a.autoRenew())return;
        String key=eventKey==null?"renew:"+a.paidThrough():eventKey;
        int inserted=jdbc.update("INSERT INTO demo_billing_events(user_id,request_id,outcome) VALUES (?,?,?) ON CONFLICT DO NOTHING",id,key,a.demoCardOk()?"SUCCESS":"FAILED");
        if(inserted==0)return;
        if(a.demoCardOk())jdbc.update("UPDATE subscriptions SET paid_through=?,payment_status='ACTIVE',updated_at=? WHERE user_id=?",Timestamp.from(now.plus(Duration.ofDays(30))),Timestamp.from(now),id);
        else jdbc.update("UPDATE subscriptions SET payment_status='PAST_DUE',updated_at=? WHERE user_id=?",Timestamp.from(now),id);
    }
    @Transactional
    public void renewDue() {
        if(!demoEnabled)return;
        Instant now=clock.instant();
        var ids=jdbc.queryForList("SELECT user_id FROM subscriptions WHERE auto_renew=true AND payment_status='ACTIVE' AND paid_through<=? FOR UPDATE SKIP LOCKED",Long.class,Timestamp.from(now));
        for(long id:ids)renewLocked(id,now,null);
    }
    public List<Map<String,Object>> users(long actor, String query) {
        requireAdmin(actor);
        String term=query==null?"":query.trim();if(term.length()>80)throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Từ khóa quá dài.");
        return jdbc.queryForList("""
            SELECT u.id,u.username,u.email,u.app_role AS role,
             CASE WHEN s.paid_through>now() THEN 'PRO' ELSE 'FREE' END AS plan,
             s.paid_through FROM users u LEFT JOIN subscriptions s ON s.user_id=u.id
             WHERE u.username ILIKE ? OR u.email ILIKE ? ORDER BY u.id LIMIT 50
            ""","%"+term+"%","%"+term+"%");
    }
    @Transactional
    public Access manage(long actor,long target,String role,boolean pro) {
        // Serialize role changes so two concurrent requests cannot remove the last administrator.
        jdbc.queryForList("SELECT id FROM users WHERE app_role='ADMIN' ORDER BY id FOR UPDATE");
        requireAdmin(actor);lockUser(target);
        if(!Set.of("USER","ADMIN").contains(role))throw new ResponseStatusException(HttpStatus.BAD_REQUEST,"Vai trò không hợp lệ.");
        if(actor==target && !"ADMIN".equals(role))throw new ResponseStatusException(HttpStatus.CONFLICT,"Không thể tự hạ quyền quản trị.");
        jdbc.update("UPDATE users SET app_role=?,row_version=row_version+1 WHERE id=?",role,target);
        jdbc.update("UPDATE subscriptions SET paid_through=?,auto_renew=false,payment_status=?,updated_at=? WHERE user_id=?",pro?Timestamp.from(access(target).paidThrough()!=null && access(target).paidThrough().isAfter(clock.instant())?access(target).paidThrough():clock.instant().plus(Duration.ofDays(30))):null,pro?"ACTIVE":"FREE",Timestamp.from(clock.instant()),target);
        return access(target);
    }
}
