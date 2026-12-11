ALTER TABLE customer_creds ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE;

CREATE TABLE feedback (
    feedback_id BIGSERIAL PRIMARY KEY,
    session_id TEXT NOT NULL,
    turn_index INT NOT NULL,
    rating TEXT NOT NULL CHECK (rating IN ('up', 'down')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);