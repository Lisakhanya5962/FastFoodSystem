
"""Protect recorded purchase records.

Revision ID: ff6019ad3285
Revises: 7369c5e8b091
Create Date: 2026-11-29 12:15:11.662325
"""

from alembic import op


revision = "ff6019ad3285"
down_revision = "7369c5e8b091"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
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

    elif bind.dialect.name == "postgresql":
        # Reusable function for protecting recorded financial and
        # inventory records. The stock movement migration also uses it.
        op.execute("""
            CREATE FUNCTION prevent_recorded_changes()
            RETURNS trigger
            LANGUAGE plpgsql
            AS $$
            DECLARE
                error_message TEXT;
            BEGIN
                IF TG_TABLE_NAME = 'stock_purchases' THEN
                    IF TG_OP = 'UPDATE' THEN
                        error_message :=
                            'Recorded purchases cannot be modified.';
                    ELSE
                        error_message :=
                            'Recorded purchases cannot be deleted.';
                    END IF;

                ELSIF TG_TABLE_NAME = 'purchase_items' THEN
                    IF TG_OP = 'UPDATE' THEN
                        error_message :=
                            'Recorded purchase items cannot be modified.';
                    ELSE
                        error_message :=
                            'Recorded purchase items cannot be deleted.';
                    END IF;

                ELSIF TG_TABLE_NAME = 'stock_movements' THEN
                    IF TG_OP = 'UPDATE' THEN
                        error_message :=
                            'Recorded stock movements cannot be modified.';
                    ELSE
                        error_message :=
                            'Recorded stock movements cannot be deleted.';
                    END IF;

                ELSE
                    RAISE EXCEPTION
                        'Unsupported table for recorded-change protection: %',
                        TG_TABLE_NAME;
                END IF;

                RAISE EXCEPTION '%', error_message;
            END;
            $$;
        """)

        op.execute("""
            CREATE TRIGGER prevent_stock_purchase_update
            BEFORE UPDATE ON stock_purchases
            FOR EACH ROW
            EXECUTE FUNCTION prevent_recorded_changes();
        """)

        op.execute("""
            CREATE TRIGGER prevent_stock_purchase_delete
            BEFORE DELETE ON stock_purchases
            FOR EACH ROW
            EXECUTE FUNCTION prevent_recorded_changes();
        """)

        op.execute("""
            CREATE TRIGGER prevent_purchase_item_update
            BEFORE UPDATE ON purchase_items
            FOR EACH ROW
            EXECUTE FUNCTION prevent_recorded_changes();
        """)

        op.execute("""
            CREATE TRIGGER prevent_purchase_item_delete
            BEFORE DELETE ON purchase_items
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

    elif bind.dialect.name == "postgresql":
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_purchase_item_delete
            ON purchase_items;
        """)
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_purchase_item_update
            ON purchase_items;
        """)
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_stock_purchase_delete
            ON stock_purchases;
        """)
        op.execute("""
            DROP TRIGGER IF EXISTS prevent_stock_purchase_update
            ON stock_purchases;
        """)

        # This function is also used by the later stock movement
        # migration. Alembic downgrades that migration first.
        op.execute("DROP FUNCTION IF EXISTS prevent_recorded_changes();")

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )
