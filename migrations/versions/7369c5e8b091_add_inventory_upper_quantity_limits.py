
"""add inventory upper quantity limits

Revision ID: 7369c5e8b091
Revises: 7695c267620c
Create Date: 2026-11-29
"""

from alembic import op


# Revision identifiers, used by Alembic.
revision = "7369c5e8b091"
down_revision = "7695c267620c"
branch_labels = None
depends_on = None


MAX_QUANTITY = "999999999.999"


def upgrade():
    # Protect ingredient stock and reorder levels on INSERT.
    op.execute(f"""
        CREATE TRIGGER trg_ingredients_upper_limit_insert
        BEFORE INSERT ON ingredients
        FOR EACH ROW
        WHEN NEW.quantity_on_hand > {MAX_QUANTITY}
          OR NEW.reorder_level > {MAX_QUANTITY}
        BEGIN
            SELECT RAISE(
                ABORT,
                'Ingredient stock and reorder level exceed the maximum.'
            );
        END;
    """)

    # Protect ingredient stock and reorder levels on UPDATE.
    op.execute(f"""
        CREATE TRIGGER trg_ingredients_upper_limit_update
        BEFORE UPDATE OF quantity_on_hand, reorder_level
        ON ingredients
        FOR EACH ROW
        WHEN NEW.quantity_on_hand > {MAX_QUANTITY}
          OR NEW.reorder_level > {MAX_QUANTITY}
        BEGIN
            SELECT RAISE(
                ABORT,
                'Ingredient stock and reorder level exceed the maximum.'
            );
        END;
    """)

    # Stock movements may be positive or negative, but must remain
    # within the Numeric(12, 3) range and cannot be zero.
    op.execute(f"""
        CREATE TRIGGER trg_stock_movements_upper_limit_insert
        BEFORE INSERT ON stock_movements
        FOR EACH ROW
        WHEN NEW.quantity < -{MAX_QUANTITY}
          OR NEW.quantity > {MAX_QUANTITY}
        BEGIN
            SELECT RAISE(
                ABORT,
                'Stock movement quantity is outside the permitted range.'
            );
        END;
    """)

    op.execute(f"""
        CREATE TRIGGER trg_stock_movements_upper_limit_update
        BEFORE UPDATE OF quantity
        ON stock_movements
        FOR EACH ROW
        WHEN NEW.quantity < -{MAX_QUANTITY}
          OR NEW.quantity > {MAX_QUANTITY}
        BEGIN
            SELECT RAISE(
                ABORT,
                'Stock movement quantity is outside the permitted range.'
            );
        END;
    """)

    # Purchase quantities and unit costs must fit their
    # corresponding Numeric database column limits.
    op.execute(f"""
        CREATE TRIGGER trg_purchase_items_limits_insert
        BEFORE INSERT ON purchase_items
        FOR EACH ROW
        WHEN NEW.quantity <= 0
          OR NEW.quantity > {MAX_QUANTITY}
          OR NEW.unit_cost < 0
          OR NEW.unit_cost > 99999999.99
        BEGIN
            SELECT RAISE(
                ABORT,
                'Purchase item quantity or unit cost is outside the permitted range.'
            );
        END;
    """)

    op.execute(f"""
        CREATE TRIGGER trg_purchase_items_limits_update
        BEFORE UPDATE OF quantity, unit_cost
        ON purchase_items
        FOR EACH ROW
        WHEN NEW.quantity <= 0
          OR NEW.quantity > {MAX_QUANTITY}
          OR NEW.unit_cost < 0
          OR NEW.unit_cost > 99999999.99
        BEGIN
            SELECT RAISE(
                ABORT,
                'Purchase item quantity or unit cost is outside the permitted range.'
            );
        END;
    """)


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS trg_purchase_items_limits_update"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_purchase_items_limits_insert"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_movements_upper_limit_update"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_stock_movements_upper_limit_insert"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_ingredients_upper_limit_update"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_ingredients_upper_limit_insert"
    )
