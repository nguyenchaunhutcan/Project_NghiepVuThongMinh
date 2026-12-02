package com.equifolio.ledger;

import com.equifolio.market.*;
import com.equifolio.profile.*;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;
import org.springframework.http.HttpStatus;
import org.springframework.web.server.ResponseStatusException;
import java.math.BigDecimal;
import java.time.LocalDate;
import java.util.*;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;

class LedgerOwnershipSecurityTest {
    final AccountRepository accounts = mock(AccountRepository.class);
    final TransactionRepository transactions = mock(TransactionRepository.class);
    final EntryRepository entries = mock(EntryRepository.class);
    final AssetRepository assets = mock(AssetRepository.class);
    final SavingsDepositRepository deposits = mock(SavingsDepositRepository.class);
    final LedgerService service = new LedgerService(accounts, transactions, entries, assets,
            mock(UserRepository.class), mock(MarketService.class), deposits, mock(PortfolioSnapshotRepository.class));

    @ParameterizedTest @ValueSource(longs = {20L, 999L})
    void otherOwnersAndMissingObjectsAreIndistinguishableAndNeverWritten(long id) {
        // Deposit 20 belongs to B (2); user A (1) must not reach any mutation.
        SavingsDeposit victim = deposit();
        when(deposits.findByIdAndUserId(20L, 2L)).thenReturn(Optional.of(victim));
        for (Runnable operation : List.<Runnable>of(
                () -> service.toggleAutoRollover(1L, id, true),
                () -> service.settleSavingsDeposit(1L, id),
                () -> service.getEntriesByTransactionId(1L, id))) {
            assertEquals(HttpStatus.NOT_FOUND, assertThrows(ResponseStatusException.class, operation::run).getStatusCode());
        }
        assertFalse(victim.getAutoRollover());
        assertEquals("ACTIVE", victim.getStatus());
        assertEquals(new BigDecimal("1000000"), victim.getAccount().getBalance());
        verify(deposits, never()).save(any());
        verify(deposits, never()).findById(anyLong());
        verifyNoInteractions(accounts, assets, entries);
        verify(transactions, never()).save(any());
    }

    @Test void ownerCanReadEntriesIncludingAnEmptyTransaction() {
        when(transactions.existsByIdAndUserId(20L, 2L)).thenReturn(true);
        List<Entry> expected = List.of(new Entry());
        when(entries.findByTransactionId(20L)).thenReturn(expected);
        assertSame(expected, service.getEntriesByTransactionId(2L, 20L));
        when(entries.findByTransactionId(20L)).thenReturn(List.of());
        assertTrue(service.getEntriesByTransactionId(2L, 20L).isEmpty());
    }

    @Test void ownerCanChangeRolloverAndSettleIntoTheirOwnWallet() {
        SavingsDeposit deposit = deposit();
        when(deposits.findByIdAndUserId(20L, 2L)).thenReturn(Optional.of(deposit));
        service.toggleAutoRollover(2L, 20L, true);
        assertTrue(deposit.getAutoRollover());

        Asset vnd = deposit.getAccount().getAsset();
        Account wallet = new Account(deposit.getUser(), "VND_WALLET", vnd, BigDecimal.ZERO);
        Account income = new Account(deposit.getUser(), "INTEREST_INCOME", vnd, BigDecimal.ZERO);
        when(accounts.findByUserIdAndAccountCode(2L, "VND_WALLET")).thenReturn(Optional.of(wallet));
        when(accounts.findByUserIdAndAccountCode(2L, "INTEREST_INCOME")).thenReturn(Optional.of(income));
        when(assets.findById("VND")).thenReturn(Optional.of(vnd));
        when(accounts.save(any())).thenAnswer(inv -> inv.getArgument(0));
        when(transactions.save(any())).thenAnswer(inv -> {
            Transaction tx = inv.getArgument(0); tx.setId(30L);
            assertSame(deposit.getUser(), tx.getUser());
            assertEquals(0, tx.getEntries().stream().map(Entry::getMonetaryValue).reduce(BigDecimal.ZERO, BigDecimal::add).signum());
            return tx;
        });
        service.settleSavingsDeposit(2L, 20L);
        assertEquals(new BigDecimal("1001000"), wallet.getBalance());
        assertEquals(BigDecimal.ZERO, deposit.getAccount().getBalance());
        assertEquals("SETTLED", deposit.getStatus());
        verify(accounts, never()).findByUserIdAndAccountCode(eq(1L), anyString());
    }

    private SavingsDeposit deposit() {
        User owner = new User(); owner.setId(2L);
        Asset vnd = new Asset("VND", "VND", "CASH");
        SavingsDeposit d = new SavingsDeposit(); d.setId(20L); d.setUser(owner);
        d.setAccount(new Account(owner, "SAVINGS_TEST", vnd, new BigDecimal("1000000")));
        d.setPrincipalAmount(new BigDecimal("1000000")); d.setInterestRate(new BigDecimal("3.65"));
        d.setStartDate(LocalDate.now().minusDays(10)); d.setMaturityDate(LocalDate.now());
        d.setTermMonths(1); d.setBankName("Test"); d.setStatus("ACTIVE"); d.setAutoRollover(false);
        return d;
    }
}
