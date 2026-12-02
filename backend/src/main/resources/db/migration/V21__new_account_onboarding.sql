CREATE TABLE account_onboarding (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    steps INTEGER NOT NULL DEFAULT 0 CHECK (steps IN (0,1,3,7,15)),
    completed_at TIMESTAMPTZ
);
-- Existing accounts do not receive onboarding retroactively.
INSERT INTO account_onboarding(user_id, steps, completed_at)
SELECT id, 15, CURRENT_TIMESTAMP FROM users;
