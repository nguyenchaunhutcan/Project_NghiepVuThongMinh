ALTER TABLE users ADD COLUMN app_role VARCHAR(16) NOT NULL DEFAULT 'USER'
    CHECK (app_role IN ('USER', 'ADMIN'));
CREATE TABLE subscriptions (
    user_id BIGINT PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    paid_through TIMESTAMPTZ,
    auto_renew BOOLEAN NOT NULL DEFAULT FALSE,
    demo_card_ok BOOLEAN NOT NULL DEFAULT TRUE,
    payment_status VARCHAR(16) NOT NULL DEFAULT 'FREE'
        CHECK (payment_status IN ('FREE', 'ACTIVE', 'PAST_DUE', 'CANCELED')),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE TABLE demo_billing_events (
    user_id BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    request_id VARCHAR(100) NOT NULL,
    outcome VARCHAR(16) NOT NULL CHECK (outcome IN ('SUCCESS', 'FAILED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY(user_id, request_id)
);
