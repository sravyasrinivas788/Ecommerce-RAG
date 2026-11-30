CREATE TABLE audit_log (
    id BIGSERIAL PRIMARY KEY,
    table_name TEXT NOT NULL,
    row_pk TEXT NOT NULL,
    operation TEXT NOT NULL,         
    old_data JSONB,
    new_data JSONB,
    changed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_log_table_pk ON audit_log(table_name, row_pk);
CREATE INDEX idx_audit_log_changed_at ON audit_log(changed_at);

CREATE OR REPLACE FUNCTION notify_content_change() RETURNS trigger AS $$
DECLARE
  pk_value text;
BEGIN
  IF TG_OP = 'DELETE' THEN
    pk_value := (row_to_json(OLD)->>TG_ARGV[0]);
  ELSE
    pk_value := (row_to_json(NEW)->>TG_ARGV[0]);
  END IF;

  INSERT INTO audit_log (table_name, row_pk, operation, old_data, new_data)
  VALUES (
    TG_ARGV[1],
    pk_value,
    TG_OP,
    CASE WHEN TG_OP IN ('UPDATE', 'DELETE') THEN row_to_json(OLD)::jsonb END,
    CASE WHEN TG_OP IN ('INSERT', 'UPDATE') THEN row_to_json(NEW)::jsonb END
  );

  PERFORM pg_notify('content_changes', TG_ARGV[1] || ':' || TG_OP || ':' || pk_value);
  RETURN COALESCE(NEW, OLD);
END;
$$ LANGUAGE plpgsql;