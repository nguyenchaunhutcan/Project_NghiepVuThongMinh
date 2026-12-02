package com.equifolio.ledger;

import java.math.BigDecimal;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;

/** Remove completed deposits from the owner's list without deleting their ledger history. */
@Service
public class SavingsArchiveService {
    private final SavingsDepositRepository deposits;

    public SavingsArchiveService(SavingsDepositRepository deposits) {
        this.deposits = deposits;
    }

    @Transactional
    public void archive(Long userId, Long depositId) {
        SavingsDeposit deposit = deposits.findByIdAndUserId(depositId, userId)
                .orElseThrow(() -> new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy sổ tiết kiệm"));
        if ("ARCHIVED".equalsIgnoreCase(deposit.getStatus())) return;
        if (!"SETTLED".equalsIgnoreCase(deposit.getStatus()) && !"CLOSED".equalsIgnoreCase(deposit.getStatus())) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Chỉ có thể xóa sổ đã tất toán hoặc đã đóng.");
        }
        if (deposit.getAccount() == null || deposit.getAccount().getBalance() == null
                || deposit.getAccount().getBalance().compareTo(BigDecimal.ZERO) != 0) {
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Sổ vẫn còn số dư, chưa thể xóa khỏi danh sách.");
        }
        // ARCHIVED is a terminal display state in the existing VARCHAR status column.
        // Account balances, transactions, entries and snapshots remain untouched.
        deposit.setStatus("ARCHIVED");
        deposits.save(deposit);
    }
}
