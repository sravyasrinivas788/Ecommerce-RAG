CREATE TABLE escalation_tickets (
    ticket_id BIGSERIAL PRIMARY KEY,
    session_id TEXT,
    conversation JSONB NOT NULL,
    retrieved_docs JSONB,
    reason TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ
);
CREATE INDEX idx_escalation_tickets_status ON escalation_tickets(status);