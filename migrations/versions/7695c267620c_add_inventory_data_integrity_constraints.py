
"""Add inventory data integrity constraints.

Revision ID: 7695c267620c
Revises: a91f6c2d8e40
Create Date: 2026-11-29
"""

from alembic import op


revision = "7695c267620c"
down_revision = "a91f6c2d8e40"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        # Ingredients: prevent negative stock and reorder levels.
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

        # Stock movements: prevent zero quantities and invalid types.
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

    elif bind.dialect.name == "postgresql":
        # Ingredients
        op.create_check_constraint(
            "ck_ingredients_nonnegative_quantity",
            "ingredients",
            "quantity_on_hand >= 0",
        )
        op.create_check_constraint(
            "ck_ingredients_nonnegative_reorder_level",
            "ingredients",
            "reorder_level >= 0",
        )

        # Stock movements
        op.create_check_constraint(
            "ck_stock_movements_nonzero_quantity",
            "stock_movements",
            "quantity <> 0",
        )
        op.create_check_constraint(
            "ck_stock_movements_valid_type",
            "stock_movements",
            "movement_type IN ('PURCHASE', 'SALE', 'ADJUSTMENT', 'WASTE', 'RETURN')",
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )


def downgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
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

    elif bind.dialect.name == "postgresql":
        op.drop_constraint(
            "ck_stock_movements_valid_type",
            "stock_movements",
            type_="check",
        )
        op.drop_constraint(
            "ck_stock_movements_nonzero_quantity",
            "stock_movements",
            type_="check",
        )
        op.drop_constraint(
            "ck_ingredients_nonnegative_reorder_level",
            "ingredients",
            type_="check",
        )
        op.drop_constraint(
            "ck_ingredients_nonnegative_quantity",
            "ingredients",
            type_="check",
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )
