package com.equifolio.adminforecast;
import com.equifolio.auth.UserPrincipal;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.security.core.Authentication;
import org.springframework.stereotype.Component;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
/** Pin the existing administrator's immutable ID as well as their current username. */
@Component
public class AdminForecastAccess {
 private final long adminId;
 public AdminForecastAccess(@Value("${ADMIN_FORECAST_USER_ID:0}") long adminId){this.adminId=adminId;}
 public boolean allowed(Authentication auth){
  return auth!=null && auth.isAuthenticated() && auth.getPrincipal() instanceof UserPrincipal p
   && p.getAuthorities().stream().anyMatch(a -> "ROLE_ADMIN".equals(a.getAuthority()));
 }
 public void require(Authentication auth){if(!allowed(auth)) throw new ResponseStatusException(HttpStatus.FORBIDDEN,"Bạn không có quyền sử dụng tính năng này.");}
}
