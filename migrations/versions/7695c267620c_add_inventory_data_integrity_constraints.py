
"""add inventory data integrity constraints

Revision ID: 7695c267620c
Revises: a91f6c2d8e40
Create Date: 2026-11-29
"""

from alembic import op


# Revision identifiers.
revision = "7695c267620c"
down_revision = "a91f6c2d8e40"
branch_labels = None
depends_on = None


def upgrade():
    # Ingredients must never have negative stock or reorder levels.
    op.execute("""
        CREATE TRIGGER trg_ingredients_integrity_insert
        BEFORE INSERT ON ingredients
        FOR EACH ROW
        WHEN NEW.quantity_on_hand < 0
          OR NEW.reorder_level < 0
        BEGIN
            SELECT RAISE(
                ABORT,
                'Ingredient stock and reorder level cannot be negative.'
            );
        END;
    """)

    op.execute("""
        CREATE TRIGGER trg_ingredients_integrity_update
        BEFORE UPDATE OF quantity_on_hand, reorder_level
        ON ingredients
        FOR EACH ROW
        WHEN NEW.quantity_on_hand < 0
          OR NEW.reorder_level < 0
        BEGIN
            SELECT RAISE(
                ABORT,
                'Ingredient stock and reorder level cannot be negative.'
            );
        END;
    """)

    # Stock movements must have a non-zero quantity.
    # Their type must be one of the supported movement types.
    op.execute("""
        CREATE TRIGGER trg_stock_movements_integrity_insert
        BEFORE INSERT ON stock_movements
        FOR EACH ROW
        WHEN NEW.quantity = 0
          OR NEW.movement_type NOT IN (
              'PURCHASE',
              'SALE',
              'ADJUSTMENT',
              'WASTE',
              'RETURN'
          )
        BEGIN
            SELECT RAISE(
                ABORT,
                'Invalid stock movement quantity or type.'
            );
        END;
    """)

    op.execute("""
        CREATE TRIGGER trg_stock_movements_integrity_update
        BEFORE UPDATE OF quantity, movement_type
        ON stock_movements
        FOR EACH ROW
        WHEN NEW.quantity = 0
          OR NEW.movement_type NOT IN (
              'PURCHASE',
              'SALE',
              'ADJUSTMENT',
              'WASTE',
              'RETURN'
          )
        BEGIN
            SELECT RAISE(
                ABORT,
                'Invalid stock movement quantity or type.'
            );
        END;
    """)


def downgrade():
    op.execute(
        "DROP TRIGGER IF EXISTS "
        "trg_stock_movements_integrity_update"
    )

    op.execute(
        "DROP TRIGGER IF EXISTS "
        "trg_stock_movements_integrity_insert"
    )

    op.execute(
        "DROP TRIGGER IF EXISTS "
        "trg_ingredients_integrity_update"
    )

    op.execute(
        "DROP TRIGGER IF EXISTS "
        "trg_ingredients_integrity_insert"
    )
