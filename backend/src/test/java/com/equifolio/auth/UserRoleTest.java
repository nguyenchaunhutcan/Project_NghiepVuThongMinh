package com.equifolio.auth;
import com.equifolio.profile.User;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class UserRoleTest {
 @Test void rolesComeFromStoredUserAndDefaultToUser(){
  User u=new User();u.setId(8L);u.setUsername("admin");u.setPasswordHash("unused");assertEquals("USER",u.getRole());assertTrue(UserPrincipal.create(u).getAuthorities().stream().anyMatch(a->a.getAuthority().equals("ROLE_USER")));
  u.setRole("ADMIN");assertTrue(UserPrincipal.create(u).getAuthorities().stream().anyMatch(a->a.getAuthority().equals("ROLE_ADMIN")));
  assertThrows(IllegalArgumentException.class,()->u.setRole("PRO"));
 }
}
