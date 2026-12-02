package com.equifolio.ledger;

import com.equifolio.auth.UserPrincipal;
import com.equifolio.common.GlobalExceptionHandler;
import com.equifolio.market.*;
import com.equifolio.profile.*;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.test.web.servlet.setup.MockMvcBuilders;
import org.springframework.web.server.ResponseStatusException;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.delete;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

class SavingsArchiveServiceTest {
    final SavingsDepositRepository deposits = mock(SavingsDepositRepository.class);
    final SavingsArchiveService archives = new SavingsArchiveService(deposits);
    @AfterEach void clearIdentity() { SecurityContextHolder.clearContext(); }

    private SavingsDeposit deposit(String status) {
        User owner = new User(); owner.setId(2L);
        Asset vnd = new Asset("VND", "VND", "CASH");
        SavingsDeposit deposit = new SavingsDeposit(); deposit.setId(20L); deposit.setUser(owner);
        deposit.setBankName("Vietcombank"); deposit.setTermMonths(3); deposit.setStatus(status);
        deposit.setPrincipalAmount(new BigDecimal("100000000")); deposit.setAccruedInterest(new BigDecimal("1209863"));
        deposit.setInterestRate(new BigDecimal("4.8")); deposit.setStartDate(LocalDate.of(2024,10,21)); deposit.setMaturityDate(LocalDate.of(2025,1,21));
        deposit.setAccount(new Account(owner,"SAVINGS_OLD",vnd,BigDecimal.ZERO));
        return deposit;
    }

    @ParameterizedTest @ValueSource(strings = {"SETTLED", "CLOSED"})
    void ownerCanRemoveCompletedDepositWithoutChangingMoneyOrDeletingRecords(String status) {
        SavingsDeposit deposit = deposit(status);
        when(deposits.findByIdAndUserId(20L,2L)).thenReturn(Optional.of(deposit));
        archives.archive(2L,20L);
        assertEquals("ARCHIVED",deposit.getStatus()); assertEquals(BigDecimal.ZERO,deposit.getAccount().getBalance());
        assertEquals(new BigDecimal("100000000"),deposit.getPrincipalAmount()); assertEquals(new BigDecimal("1209863"),deposit.getAccruedInterest());
        verify(deposits).save(deposit);verify(deposits,never()).delete(any());verify(deposits,never()).deleteById(anyLong());
        // Retrying the same request remains successful without another write.
        archives.archive(2L,20L);verify(deposits,times(1)).save(any());
    }

    @ParameterizedTest @ValueSource(strings = {"ACTIVE", "UNKNOWN"})
    void activeOrUnknownStatusCannotBeRemoved(String status) {
        SavingsDeposit deposit = deposit(status);
        when(deposits.findByIdAndUserId(20L,2L)).thenReturn(Optional.of(deposit));
        assertEquals(HttpStatus.CONFLICT,assertThrows(ResponseStatusException.class,()->archives.archive(2L,20L)).getStatusCode());
        assertEquals(status,deposit.getStatus());verify(deposits,never()).save(any());
    }

    @Test void completedDepositWithRemainingBalanceCannotBeRemoved() {
        SavingsDeposit deposit = deposit("SETTLED");deposit.getAccount().setBalance(BigDecimal.ONE);
        when(deposits.findByIdAndUserId(20L,2L)).thenReturn(Optional.of(deposit));
        assertEquals(HttpStatus.CONFLICT,assertThrows(ResponseStatusException.class,()->archives.archive(2L,20L)).getStatusCode());
        assertEquals(BigDecimal.ONE,deposit.getAccount().getBalance());verify(deposits,never()).save(any());
    }

    @Test void anotherOwnerAndMissingIdBothReturnNotFound() {
        SavingsDeposit victim = deposit("SETTLED");when(deposits.findByIdAndUserId(20L,2L)).thenReturn(Optional.of(victim));
        for(long id:List.of(20L,999L)) assertEquals(HttpStatus.NOT_FOUND,assertThrows(ResponseStatusException.class,()->archives.archive(1L,id)).getStatusCode());
        assertEquals("SETTLED",victim.getStatus());verify(deposits,never()).findById(anyLong());verify(deposits,never()).save(any());
    }

    @Test void archivedDepositsStayOutOfTheOwnersVisibleList() {
        SavingsDeposit archived = deposit("ARCHIVED"),settled=deposit("SETTLED"),active=deposit("ACTIVE");
        settled.setId(21L);active.setId(22L);
        when(deposits.findByUserIdOrderByCreatedAtDesc(2L)).thenReturn(List.of(archived,settled,active));
        LedgerService ledger=new LedgerService(mock(AccountRepository.class),mock(TransactionRepository.class),mock(EntryRepository.class),mock(AssetRepository.class),mock(UserRepository.class),mock(MarketService.class),deposits,mock(PortfolioSnapshotRepository.class));
        assertEquals(List.of(21L,22L),ledger.getSavingsDepositsByUserId(2L).stream().map(SavingsDepositDTO::getId).toList());
        verify(deposits,never()).save(any());
    }

    @Test void endpointUsesAuthenticatedOwnerAndRejectsAnonymous() throws Exception {
        SavingsArchiveService service=mock(SavingsArchiveService.class);
        var mvc=MockMvcBuilders.standaloneSetup(new SavingsArchiveController(service)).setControllerAdvice(new GlobalExceptionHandler()).build();
        mvc.perform(delete("/api/v1/ledger/savings/20")).andExpect(status().isUnauthorized());verifyNoInteractions(service);
        var principal=new UserPrincipal(2L,"owner","owner@example.test","unused");
        SecurityContextHolder.getContext().setAuthentication(new UsernamePasswordAuthenticationToken(principal,null,principal.getAuthorities()));
        mvc.perform(delete("/api/v1/ledger/savings/20?userId=1")).andExpect(status().isOk()).andExpect(jsonPath("$.status").value("SUCCESS"));
        verify(service).archive(2L,20L);verifyNoMoreInteractions(service);
    }
}
