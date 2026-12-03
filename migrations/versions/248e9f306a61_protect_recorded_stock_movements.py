
"""Protect recorded stock movements.

Revision ID: 248e9f306a61
Revises: ff6019ad3285
"""

from alembic import op


revision = "248e9f306a61"
down_revision = "ff6019ad3285"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        # Prevent modification of recorded stock movements.
        op.execute("""
            CREATE TRIGGER prevent_stock_movement_update
            BEFORE UPDATE ON stock_movements
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Recorded stock movements cannot be modified.'
                );
            END;
        """)

        # Prevent deletion of recorded stock movements.
        op.execute("""
            CREATE TRIGGER prevent_stock_movement_delete
            BEFORE DELETE ON stock_movements
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Recorded stock movements cannot be deleted.'
                );
            END;
        """)

    elif bind.dialect.name == "postgresql":
        op.execute("""
            CREATE TRIGGER prevent_stock_movement_update
            BEFORE UPDATE ON stock_movements
            FOR EACH ROW
            EXECUTE FUNCTION prevent_recorded_changes();
        """)

        op.execute("""
            CREATE TRIGGER prevent_stock_movement_delete
            BEFORE DELETE ON stock_movements
            FOR EACH ROW
            EXECUTE FUNCTION prevent_recorded_changes();
        """)

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )


def downgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        op.execute(
            "DROP TRIGGER IF EXISTS prevent_stock_movement_delete"
        )
        op.execute(
            "DROP TRIGGER IF EXISTS prevent_stock_movement_update"
        )

    elif bind.dialect.name == "postgresql":
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_stock_movement_delete
            ON stock_movements;
        """)
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_stock_movement_update
            ON stock_movements;
        """)

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )
