
"""protect recorded purchase records

Revision ID: ff6019ad3285
Revises: 7369c5e8b091
Create Date: 2026-11-29 12:15:11.662325

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = "ff6019ad3285"
down_revision = "7369c5e8b091"
branch_labels = None
depends_on = None


def upgrade():
    # Prevent modification of recorded supplier purchases.
    op.execute("""
        CREATE TRIGGER prevent_stock_purchase_update
        BEFORE UPDATE ON stock_purchases
        BEGIN
            SELECT RAISE(
                ABORT,
                'Recorded purchases cannot be modified.'
            );
        END;
    """)

    # Prevent deletion of recorded supplier purchases.
    op.execute("""
        CREATE TRIGGER prevent_stock_purchase_delete
        BEFORE DELETE ON stock_purchases
        BEGIN
            SELECT RAISE(
                ABORT,
                'Recorded purchases cannot be deleted.'
            );
        END;
    """)

    # Prevent modification of recorded purchase line items.
    op.execute("""
        CREATE TRIGGER prevent_purchase_item_update
        BEFORE UPDATE ON purchase_items
        BEGIN
            SELECT RAISE(
                ABORT,
                'Recorded purchase items cannot be modified.'
            );
        END;
    """)

    # Prevent deletion of recorded purchase line items.
    op.execute("""
        CREATE TRIGGER prevent_purchase_item_delete
        BEFORE DELETE ON purchase_items
        BEGIN
            SELECT RAISE(
                ABORT,
                'Recorded purchase items cannot be deleted.'
            );
        END;
    """)


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_purchase_item_delete"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_purchase_item_update"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_stock_purchase_delete"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS prevent_stock_purchase_update"
    )
