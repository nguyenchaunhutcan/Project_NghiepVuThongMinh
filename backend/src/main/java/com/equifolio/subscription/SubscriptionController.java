package com.equifolio.subscription;
import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Pattern;
import java.util.*;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
@RestController
@RequestMapping("/api/v1")
public class SubscriptionController {
 private final SubscriptionService service;
 public SubscriptionController(SubscriptionService service){this.service=service;}
 @ModelAttribute public void noCache(jakarta.servlet.http.HttpServletResponse response){response.setHeader("Cache-Control","no-store");}
 private long id(){return SecurityUtils.getCurrentUserId().orElseThrow(()->new ResponseStatusException(HttpStatus.UNAUTHORIZED));}
 public record Checkout(@NotNull Boolean success) {}
 public record Settings(@NotNull Boolean autoRenew,@NotNull Boolean cardOk) {}
 public record Management(@NotNull @Pattern(regexp="USER|ADMIN") String role,@NotNull Boolean pro) {}
 @GetMapping("/subscription") public ApiResponse<SubscriptionService.Access> status(){return ApiResponse.success(service.access(id()));}
 @PostMapping("/subscription/demo/checkout") public ApiResponse<SubscriptionService.Access> checkout(@RequestHeader("Idempotency-Key") UUID key,@Valid @RequestBody Checkout req){return ApiResponse.success("Thanh toán giả lập, không thu tiền.",service.checkout(id(),key,req.success()));}
 @PutMapping("/subscription/demo/settings") public ApiResponse<SubscriptionService.Access> settings(@Valid @RequestBody Settings req){return ApiResponse.success(service.settings(id(),req.autoRenew(),req.cardOk()));}
 @PostMapping("/subscription/demo/renew") public ApiResponse<SubscriptionService.Access> renew(@RequestHeader("Idempotency-Key") UUID key){return ApiResponse.success("Đã mô phỏng kết thúc kỳ hiện tại và xử lý gia hạn.",service.simulateRenewal(id(),key));}
 @GetMapping("/admin/users") public ApiResponse<List<Map<String,Object>>> users(@RequestParam(defaultValue="") String query){return ApiResponse.success(service.users(id(),query));}
 @PutMapping("/admin/users/{target}/access") public ApiResponse<SubscriptionService.Access> manage(@PathVariable long target,@Valid @RequestBody Management req){return ApiResponse.success(service.manage(id(),target,req.role(),req.pro()));}
}
