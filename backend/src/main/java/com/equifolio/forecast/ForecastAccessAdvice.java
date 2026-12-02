package com.equifolio.forecast;
import com.equifolio.common.ApiResponse;
import com.equifolio.subscription.SubscriptionController;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
@RestControllerAdvice(assignableTypes={ProStockForecastController.class,SubscriptionController.class})
@Order(Ordered.HIGHEST_PRECEDENCE)
public class ForecastAccessAdvice {
 @ExceptionHandler({org.springframework.web.bind.ServletRequestBindingException.class,org.springframework.web.method.annotation.MethodArgumentTypeMismatchException.class})
 public ResponseEntity<ApiResponse<Void>> badRequest(Exception error){return ResponseEntity.badRequest().body(ApiResponse.error("Thiếu Idempotency-Key hoặc tham số không hợp lệ."));}
 @ExceptionHandler(ResponseStatusException.class)
 public ResponseEntity<ApiResponse<Void>> domain(ResponseStatusException error){
  var builder=ResponseEntity.status(error.getStatusCode()).header("Cache-Control","no-store");
  if(error.getStatusCode().value()==503)builder.header("Retry-After","30");
  return builder.body(ApiResponse.error(error.getReason()));
 }
}
