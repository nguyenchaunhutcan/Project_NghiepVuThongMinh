package com.equifolio.auth;

import io.github.bucket4j.Bucket;
import io.github.bucket4j.TimeMeter;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.*;

/** Central API policy. Bounded per-instance buckets; AI quotas are persisted separately. */
public final class ApiTokenBuckets {
    private static final long IDLE_NANOS = Duration.ofMinutes(15).toNanos();
    private static final int MAX_ENTRIES = 20_000;
    private final Map<String, Entry> entries = new HashMap<>();
    private final TimeMeter time;
    private final int ipRate, ipBurst, userRate, userBurst, heavyRate, heavyBurst, writeRate, writeBurst;
    private long nextSweep;
    private static final class Entry {
        final Bucket bucket;
        long touched;
        Entry(Bucket bucket, long now) { this.bucket = bucket; this.touched = now; }
    }
    public ApiTokenBuckets(int ipRate, int ipBurst, int userRate, int userBurst, int heavyRate, int heavyBurst, int writeRate, int writeBurst) {
        this(ipRate,ipBurst,userRate,userBurst,heavyRate,heavyBurst,writeRate,writeBurst,TimeMeter.SYSTEM_NANOTIME);
    }
    ApiTokenBuckets(int ipRate, int ipBurst, int userRate, int userBurst, int heavyRate, int heavyBurst, int writeRate, int writeBurst, TimeMeter time) {
        for (int value : new int[]{ipRate,ipBurst,userRate,userBurst,heavyRate,heavyBurst,writeRate,writeBurst})
            if(value < 1) throw new IllegalArgumentException("API limits must be positive");
        this.ipRate=ipRate;this.ipBurst=ipBurst;this.userRate=userRate;this.userBurst=userBurst;
        this.heavyRate=heavyRate;this.heavyBurst=heavyBurst;this.writeRate=writeRate;this.writeBurst=writeBurst;this.time=time;
    }
    public synchronized void check(String ip, Long userId, String method, String path) {
        long now=time.currentTimeNanos();
        if(now>=nextSweep){entries.entrySet().removeIf(e->now-e.getValue().touched>=IDLE_NANOS);nextSweep=now+Duration.ofSeconds(5).toNanos();}
        String ipKey="ip:"+hash(ip);
        consume(ipKey,ipRate,ipBurst,now);
        String identity=userId==null?ipKey:"user:"+userId;
        if(userId!=null)consume(identity,userRate,userBurst,now);
        if(path.startsWith("/api/v1/optimizer/")||path.startsWith("/api/v1/research/")||path.startsWith("/api/v1/stock-forecasts")||path.startsWith("/api/v1/admin/")||path.startsWith("/api/v1/ledger/history"))
            consume("heavy:"+identity,heavyRate,heavyBurst,now);
        if(!Set.of("GET","HEAD","OPTIONS").contains(method))consume("write:"+identity,writeRate,writeBurst,now);
    }
    private void consume(String key,int perMinute,int capacity,long now){
        Entry entry=entries.get(key);
        if(entry==null){
            if(entries.size()>=MAX_ENTRIES)throw new RateLimitExceededException(60);
            var bucket=Bucket.builder().withCustomTimePrecision(time).addLimit(limit->limit.capacity(capacity).refillGreedy(perMinute,Duration.ofMinutes(1))).build();
            entry=new Entry(bucket,now);entries.put(key,entry);
        }
        entry.touched=now;
        var probe=entry.bucket.tryConsumeAndReturnRemaining(1);
        if(!probe.isConsumed())throw new RateLimitExceededException(Math.max(1,(probe.getNanosToWaitForRefill()+999_999_999L)/1_000_000_000L));
    }
    private static String hash(String value){
        try{return HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)));}
        catch(NoSuchAlgorithmException error){throw new IllegalStateException(error);}
    }
}
