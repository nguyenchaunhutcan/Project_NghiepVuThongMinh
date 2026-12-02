package com.equifolio.forecast;
import java.time.*;
import java.util.function.Supplier;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
/** Per-model breaker, one HALF_OPEN probe; stale concurrent requests cannot close a newer OPEN state. */
public final class ForecastCircuitBreaker {
 private final Clock clock;private final int threshold;private final Duration cooldown;
 private int failures;private long generation;private Instant reopenAt;private boolean probing;
 public ForecastCircuitBreaker(){this(Clock.systemUTC(),3,Duration.ofSeconds(30));}
 public ForecastCircuitBreaker(Clock clock,int threshold,Duration cooldown){this.clock=clock;this.threshold=threshold;this.cooldown=cooldown;}
 public <T> T call(Supplier<T> operation){
  final long admitted;final boolean probe;
  synchronized(this){
   if(reopenAt!=null){if(clock.instant().isBefore(reopenAt)||probing)throw unavailable();probing=true;}
   probe=probing;admitted=generation;
  }
  try {
   T result=operation.get();
   synchronized(this){if(admitted==generation && (probe||reopenAt==null)){failures=0;reopenAt=null;probing=false;if(probe)generation++;}}
   return result;
  }catch(RuntimeException error){
   if(error instanceof ResponseStatusException status && status.getStatusCode().is4xxClientError()){
    synchronized(this){if(probe&&admitted==generation)probing=false;}throw error;
   }
   synchronized(this){if(admitted==generation){failures++;if(probe||failures>=threshold){reopenAt=clock.instant().plus(cooldown);generation++;}if(probe)probing=false;}}
   throw unavailable();
  }
 }
 private ResponseStatusException unavailable(){return new ResponseStatusException(HttpStatus.SERVICE_UNAVAILABLE,"Model đang tạm gián đoạn. Hãy thử lại sau 30 giây.");}
}
