"""Database objects that SQLAlchemy metadata cannot express (PostgreSQL only)."""
from sqlalchemy import text
from sqlalchemy.engine import Connection

_FUNCTION = """
CREATE OR REPLACE FUNCTION prevent_audit_log_mutation() RETURNS TRIGGER AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only: % operations are not permitted', TG_OP;
END;
$$ LANGUAGE plpgsql;
"""


def install_audit_triggers(conn: Connection) -> None:
    """Make audit_log append-only at the database level (SRS 7.2)."""
    if conn.dialect.name != "postgresql":
        return
    conn.execute(text(_FUNCTION))
    conn.execute(text("DROP TRIGGER IF EXISTS audit_log_no_update_delete ON audit_log"))
    conn.execute(text(
        "CREATE TRIGGER audit_log_no_update_delete BEFORE UPDATE OR DELETE ON audit_log "
        "FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_mutation()"
    ))
    conn.execute(text("DROP TRIGGER IF EXISTS audit_log_no_truncate ON audit_log"))
    conn.execute(text(
        "CREATE TRIGGER audit_log_no_truncate BEFORE TRUNCATE ON audit_log "
        "FOR EACH STATEMENT EXECUTE FUNCTION prevent_audit_log_mutation()"
    ))
