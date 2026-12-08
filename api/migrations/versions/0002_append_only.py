"""append-only logs: audit, approval actions and field confirmations cannot be changed or deleted

Revision ID: 0002
Revises: 0001
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

TABLES = ("audit_logs", "approval_actions", "field_confirmations")


def upgrade() -> None:
    op.execute("""
        CREATE OR REPLACE FUNCTION vp_append_only() RETURNS trigger AS $$
        BEGIN
          -- Only an explicit purge (demo reset, deleting a never-approved draft) may cascade; it sets vp.allow_purge locally.
          IF current_setting('vp.allow_purge', true) = 'on' THEN
            IF TG_OP = 'DELETE' THEN RETURN OLD; END IF;
            RETURN NEW;
          END IF;
          RAISE EXCEPTION '% is append-only', TG_TABLE_NAME USING ERRCODE = 'insufficient_privilege';
        END;
        $$ LANGUAGE plpgsql;
    """)
    for t in TABLES:
        op.execute(f"CREATE TRIGGER {t}_append_only BEFORE UPDATE OR DELETE ON {t} FOR EACH ROW EXECUTE FUNCTION vp_append_only()")


def downgrade() -> None:
    for t in TABLES:
        op.execute(f"DROP TRIGGER IF EXISTS {t}_append_only ON {t}")
    op.execute("DROP FUNCTION IF EXISTS vp_append_only()")
