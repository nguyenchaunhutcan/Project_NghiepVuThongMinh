package com.equifolio.account;

import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;

@Service
public class OnboardingService {
    private final JdbcTemplate db;
    public OnboardingService(JdbcTemplate db) { this.db = db; }
    public record Progress(int steps, boolean completed) {}
    @Transactional
    public Progress get(long userId) {
        db.update("INSERT INTO account_onboarding(user_id) VALUES (?) ON CONFLICT DO NOTHING", userId);
        int steps = db.queryForObject("SELECT steps FROM account_onboarding WHERE user_id=?", Integer.class, userId);
        return new Progress(steps, steps == 15);
    }
    @Transactional
    public void surveySaved(long userId) {
        db.update("INSERT INTO account_onboarding(user_id,steps) VALUES (?,1) ON CONFLICT(user_id) DO UPDATE SET steps=account_onboarding.steps | 1", userId);
    }
    @Transactional
    public Progress advance(long userId, int step) {
        if (step < 2 || step > 4) throw new ResponseStatusException(HttpStatus.BAD_REQUEST, "Bước không hợp lệ");
        get(userId);
        int required = (1 << (step - 1)) - 1;
        int next = (1 << step) - 1;
        int changed = db.update("UPDATE account_onboarding SET steps=?, completed_at=CASE WHEN ?=15 THEN CURRENT_TIMESTAMP ELSE completed_at END WHERE user_id=? AND steps=?", next, next, userId, required);
        Progress result = get(userId);
        if (changed == 0 && result.steps() < next)
            throw new ResponseStatusException(HttpStatus.CONFLICT, "Vui lòng hoàn tất các bước trước");
        return result;
    }
}
