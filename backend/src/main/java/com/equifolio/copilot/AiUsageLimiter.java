package com.equifolio.copilot;

import com.equifolio.auth.RateLimitExceededException;
import com.equifolio.subscription.SubscriptionService;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Durable 5 calls in any rolling 60 seconds; FREE 20/day, PRO 200/day (UTC+7). */
@Service
public class AiUsageLimiter {
    private static final ZoneId ZONE=ZoneId.of("Asia/Ho_Chi_Minh");
    private final JdbcTemplate db;
    private final SubscriptionService subscriptions;
    private final Clock clock;
    @Autowired public AiUsageLimiter(JdbcTemplate db,SubscriptionService subscriptions){this(db,subscriptions,Clock.systemUTC());}
    AiUsageLimiter(JdbcTemplate db,SubscriptionService subscriptions,Clock clock){this.db=db;this.subscriptions=subscriptions;this.clock=clock;}
    private record Usage(LocalDate day,int count,String recent){}
    @Transactional
    public void consume(long userId){
        boolean pro="PRO".equals(subscriptions.access(userId).plan());
        Instant now=clock.instant();LocalDate today=now.atZone(ZONE).toLocalDate();
        db.update("INSERT INTO ai_usage_limits(user_id,usage_day) VALUES (?,?) ON CONFLICT DO NOTHING",userId,today);
        Usage usage=db.queryForObject("SELECT usage_day,day_count,recent_calls FROM ai_usage_limits WHERE user_id=? FOR UPDATE",(rs,n)->new Usage(rs.getDate(1).toLocalDate(),rs.getInt(2),rs.getString(3)),userId);
        int count=today.equals(usage.day())?usage.count():0;
        int cap=pro?200:20;
        if(count>=cap){long seconds=Math.max(1,Duration.between(now,today.plusDays(1).atStartOfDay(ZONE).toInstant()).toSeconds()+1);throw new RateLimitExceededException(seconds,"Bạn đã dùng hết "+cap+" lượt cố vấn AI hôm nay của gói "+(pro?"Pro":"Free")+". Vui lòng quay lại ngày mai.");}
        List<Long> recent=usage.recent().isBlank()?new ArrayList<>():Arrays.stream(usage.recent().split(",")).map(Long::parseLong).filter(value->value>now.toEpochMilli()-60_000).collect(Collectors.toCollection(ArrayList::new));
        if(recent.size()>=5){long seconds=Math.max(1,(recent.getFirst()+60_000-now.toEpochMilli()+999)/1000);throw new RateLimitExceededException(seconds,"Cố vấn AI chỉ nhận tối đa 5 lượt trong 1 phút. Vui lòng thử lại sau "+seconds+" giây.");}
        recent.add(now.toEpochMilli());
        db.update("UPDATE ai_usage_limits SET usage_day=?,day_count=?,recent_calls=? WHERE user_id=?",today,count+1,recent.stream().map(String::valueOf).collect(Collectors.joining(",")),userId);
    }
}
