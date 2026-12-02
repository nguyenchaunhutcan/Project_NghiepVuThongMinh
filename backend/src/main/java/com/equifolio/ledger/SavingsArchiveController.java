package com.equifolio.ledger;

import com.equifolio.auth.SecurityUtils;
import com.equifolio.common.ApiResponse;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/ledger/savings")
public class SavingsArchiveController {
    private final SavingsArchiveService archives;

    public SavingsArchiveController(SavingsArchiveService archives) {
        this.archives = archives;
    }

    @DeleteMapping("/{id}")
    public ResponseEntity<ApiResponse<Void>> delete(@PathVariable("id") Long id) {
        archives.archive(SecurityUtils.requireCurrentUserId(), id);
        return ResponseEntity.ok(ApiResponse.success("Đã xóa sổ khỏi danh sách. Lịch sử giao dịch được giữ nguyên.", null));
    }
}
