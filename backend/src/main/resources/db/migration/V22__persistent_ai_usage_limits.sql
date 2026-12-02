CREATE TABLE ai_usage_limits (
 user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 usage_day DATE NOT NULL,
 day_count INTEGER NOT NULL DEFAULT 0 CHECK(day_count >= 0),
 recent_calls VARCHAR(128) NOT NULL DEFAULT ''
);
