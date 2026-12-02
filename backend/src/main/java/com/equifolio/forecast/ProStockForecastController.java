package com.equifolio.forecast;
import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import com.equifolio.subscription.SubscriptionService;
import jakarta.servlet.http.HttpServletResponse;
import java.util.List;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
@RestController
@RequestMapping("/api/v1/stock-forecasts")
public class ProStockForecastController {
 private final SubscriptionService subscriptions;private final ProStockForecastService forecasts;
 public ProStockForecastController(SubscriptionService subscriptions,ProStockForecastService forecasts){this.subscriptions=subscriptions;this.forecasts=forecasts;}
 @ModelAttribute public void noCache(HttpServletResponse response){response.setHeader("Cache-Control","no-store");}
 @GetMapping("/models") public ApiResponse<List<ProStockForecastService.Model>> models(){return ApiResponse.success(forecasts.models());}
 @GetMapping("/{model}") public ApiResponse<ProStockForecastService.Forecast> forecast(@PathVariable String model,@RequestParam String ticker){
  long id=SecurityUtils.getCurrentUserId().orElseThrow(()->new ResponseStatusException(HttpStatus.UNAUTHORIZED));
  subscriptions.requirePro(id);return ApiResponse.success(forecasts.forecast(model,ticker));
 }
}
