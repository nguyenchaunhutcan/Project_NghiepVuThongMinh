package com.equifolio.auth;

import com.equifolio.common.CorsConfig;
import com.equifolio.copilot.*;
import com.equifolio.ledger.*;
import com.equifolio.market.*;
import com.equifolio.optimizer.PortfolioOptimizerService;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.WebMvcTest;
import org.springframework.boot.test.mock.mockito.MockBean;
import org.springframework.context.annotation.Import;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.test.web.servlet.MockMvc;
import org.springframework.test.web.servlet.request.RequestPostProcessor;
import org.springframework.web.server.ResponseStatusException;
import java.util.List;
import static org.mockito.Mockito.*;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.csrf;
import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.authentication;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.*;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

@WebMvcTest(controllers = {MarketController.class, CopilotController.class, LedgerController.class})
@Import({SecurityConfig.class, JwtAuthenticationFilter.class, JwtAuthenticationEntryPoint.class, CorsConfig.class})
class SecurityRoutesTest {
    @Autowired MockMvc mvc;
    @MockBean MarketService market;
    @MockBean ExternalMarketSyncService external;
    @MockBean CopilotService copilot;
    @MockBean AiUsageLimiter usage;
    @MockBean ApiTokenBuckets apiBuckets;
    @MockBean LedgerService ledger;
    @MockBean PortfolioOptimizerService optimizer;
    @MockBean JwtTokenProvider tokens;
    @MockBean CustomUserDetailsService users;

    @org.junit.jupiter.api.BeforeEach
    void isolateHttpRequestsFromSpringStartupCallbacks() {
        clearInvocations(market, external, copilot, ledger);
    }

    private RequestPostProcessor user() {
        UserPrincipal principal = new UserPrincipal(101L, "A", "a@example.test", "unused");
        return authentication(new UsernamePasswordAuthenticationToken(principal, null, principal.getAuthorities()));
    }

    @Test void allMarketWritesAndLegacyKeyEndpointAreDeniedBeforeHandlers() throws Exception {
        for (String path : List.of("/api/v1/market/sync", "/api/v1/market/sync-external", "/api/v1/market/stocks", "/api/v1/copilot/key")) {
            for (HttpMethod method : List.of(HttpMethod.POST, HttpMethod.PUT, HttpMethod.PATCH, HttpMethod.DELETE)) {
                mvc.perform(request(method, path).with(csrf()).contentType("application/json").content("{}"))
                        .andExpect(status().isUnauthorized());
                mvc.perform(request(method, path).with(csrf()).with(user()).contentType("application/json").content("{}"))
                        .andExpect(status().isForbidden());
            }
        }
        verifyNoInteractions(market, external, copilot, ledger);
    }

    @Test void marketReadsRemainPublicAndLedgerRequiresLogin() throws Exception {
        when(market.getAllAssets()).thenReturn(List.of());
        mvc.perform(get("/api/v1/market/assets")).andExpect(status().isOk());
        mvc.perform(get("/api/v1/ledger/accounts")).andExpect(status().isUnauthorized());
        verifyNoInteractions(ledger);
    }

    @Test void authenticatedPrincipalIsPassedForEveryObjectIdRouteAnd404IsPreserved() throws Exception {
        when(ledger.getEntriesByTransactionId(101L, 20L)).thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy giao dịch"));
        when(ledger.toggleAutoRollover(101L, 20L, true)).thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy sổ tiết kiệm"));
        when(ledger.settleSavingsDeposit(101L, 20L)).thenThrow(new ResponseStatusException(HttpStatus.NOT_FOUND, "Không tìm thấy sổ tiết kiệm"));
        mvc.perform(get("/api/v1/ledger/transactions/20/entries").with(user())).andExpect(status().isNotFound());
        mvc.perform(patch("/api/v1/ledger/savings/20/rollover?autoRollover=true").with(csrf()).with(user())).andExpect(status().isNotFound());
        mvc.perform(post("/api/v1/ledger/savings/20/settle").with(csrf()).with(user())).andExpect(status().isNotFound());
        verify(ledger).getEntriesByTransactionId(101L, 20L);
        verify(ledger).toggleAutoRollover(101L, 20L, true);
        verify(ledger).settleSavingsDeposit(101L, 20L);
    }

    @Test void chatRejectsEvenEmptyLegacyApiKeyWithoutCallingAi() throws Exception {
        for (String key : List.of("client-test-key", "")) {
            mvc.perform(post("/api/v1/copilot/chat").with(csrf()).with(user()).contentType("application/json")
                    .content("{\"message\":\"hello\",\"apiKey\":\"" + key + "\"}"))
                    .andExpect(status().isBadRequest());
        }
        verifyNoInteractions(copilot);
    }

    @Test void chatWithoutClientKeyUsesAuthenticatedUser() throws Exception {
        when(copilot.processMessage(101L, "hello", List.of())).thenReturn(new CopilotChatResponse("local response", List.of()));
        mvc.perform(post("/api/v1/copilot/chat").with(csrf()).with(user()).contentType("application/json").content("{\"message\":\"hello\"}"))
                .andExpect(status().isOk());
        verify(copilot).processMessage(101L, "hello", List.of());
    }
}
