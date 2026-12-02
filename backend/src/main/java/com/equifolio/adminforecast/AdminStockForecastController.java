package com.equifolio.adminforecast;
import com.equifolio.common.ApiResponse;
import org.springframework.security.core.Authentication;
import org.springframework.web.bind.annotation.*;
import java.util.Map;
@RestController
@RequestMapping("/api/v1/admin/stock-forecast")
public class AdminStockForecastController {
 private final AdminForecastAccess access; private final AdminStockForecastService service;
 public AdminStockForecastController(AdminForecastAccess access,AdminStockForecastService service){this.access=access;this.service=service;}
 @GetMapping("/access")
 public ApiResponse<Map<String,Boolean>> access(Authentication auth){return ApiResponse.success(Map.of("allowed",access.allowed(auth)));}
 @GetMapping
 public ApiResponse<AdminStockForecastService.Forecast> forecast(Authentication auth,@RequestParam String ticker){
  access.require(auth);return ApiResponse.success(service.forecast(ticker));
 }
}
