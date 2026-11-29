
"""protect recorded stock movements

Revision ID: 248e9f306a61
Revises: ff6019ad3285
"""

from alembic import op


# Revision identifiers, used by Alembic.
revision = "248e9f306a61"
down_revision = "ff6019ad3285"
branch_labels = None
depends_on = None


def upgrade():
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


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_stock_movement_delete"
    )

    op.execute(
        "DROP TRIGGER IF EXISTS prevent_stock_movement_update"
    )
