package com.equifolio.account;

import com.equifolio.auth.AuthController;
import com.equifolio.common.ApiResponse;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

@Order(Ordered.HIGHEST_PRECEDENCE)
@RestControllerAdvice(assignableTypes = {AccountController.class, AuthController.class})
public class AccountExceptionHandler {
    @ExceptionHandler(org.springframework.dao.DataIntegrityViolationException.class)
    public ResponseEntity<ApiResponse<Void>> duplicate() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.error("Tên đăng nhập hoặc email đã được sử dụng."));
    }
    @ExceptionHandler(org.springframework.orm.ObjectOptimisticLockingFailureException.class)
    public ResponseEntity<ApiResponse<Void>> concurrentUpdate() {
        return ResponseEntity.status(HttpStatus.CONFLICT).body(ApiResponse.error("Thông tin vừa được cập nhật ở phiên khác. Hãy tải lại trước khi lưu."));
    }
}
