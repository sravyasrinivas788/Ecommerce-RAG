CREATE TABLE security_events (
    event_id BIGSERIAL PRIMARY KEY,
    event_type TEXT NOT NULL,
    session_id TEXT,
    customer_unique_id TEXT,
    input_text TEXT NOT NULL,
    matched_pattern TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_security_events_type ON security_events(event_type);
CREATE INDEX idx_security_events_created_at ON security_events(created_at);