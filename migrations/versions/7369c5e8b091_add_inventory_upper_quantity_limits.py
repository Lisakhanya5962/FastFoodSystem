
"""Add inventory upper quantity limits.

Revision ID: 7369c5e8b091
Revises: 7695c267620c
Create Date: 2026-11-29
"""

from alembic import op


revision = "7369c5e8b091"
down_revision = "7695c267620c"
branch_labels = None
depends_on = None


MAX_QUANTITY = "999999999.999"
MAX_UNIT_COST = "99999999.99"


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        # Ingredient stock and reorder levels.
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

        # Stock movements.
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

        # Purchase quantities and unit costs.
        op.execute(f"""
            CREATE TRIGGER trg_purchase_items_limits_insert
            BEFORE INSERT ON purchase_items
            FOR EACH ROW
            WHEN NEW.quantity <= 0
              OR NEW.quantity > {MAX_QUANTITY}
              OR NEW.unit_cost < 0
              OR NEW.unit_cost > {MAX_UNIT_COST}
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
              OR NEW.unit_cost > {MAX_UNIT_COST}
            BEGIN
                SELECT RAISE(
                    ABORT,
                    'Purchase item quantity or unit cost is outside the permitted range.'
                );
            END;
        """)

    elif bind.dialect.name == "postgresql":
        # Ingredient limits.
        op.create_check_constraint(
            "ck_ingredients_quantity_upper_limit",
            "ingredients",
            f"quantity_on_hand <= {MAX_QUANTITY}",
        )
        op.create_check_constraint(
            "ck_ingredients_reorder_upper_limit",
            "ingredients",
            f"reorder_level <= {MAX_QUANTITY}",
        )

        # Stock movement limits.
        op.create_check_constraint(
            "ck_stock_movements_quantity_range",
            "stock_movements",
            f"quantity >= -{MAX_QUANTITY} AND quantity <= {MAX_QUANTITY}",
        )

        # Purchase item limits.
        op.create_check_constraint(
            "ck_purchase_items_quantity_upper_limit",
            "purchase_items",
            f"quantity <= {MAX_QUANTITY}",
        )
        op.create_check_constraint(
            "ck_purchase_items_unit_cost_range",
            "purchase_items",
            f"unit_cost >= 0 AND unit_cost <= {MAX_UNIT_COST}",
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )


def downgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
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

    elif bind.dialect.name == "postgresql":
        op.drop_constraint(
            "ck_purchase_items_unit_cost_range",
            "purchase_items",
            type_="check",
        )
        op.drop_constraint(
            "ck_purchase_items_quantity_upper_limit",
            "purchase_items",
            type_="check",
        )
        op.drop_constraint(
            "ck_stock_movements_quantity_range",
            "stock_movements",
            type_="check",
        )
        op.drop_constraint(
            "ck_ingredients_reorder_upper_limit",
            "ingredients",
            type_="check",
        )
        op.drop_constraint(
            "ck_ingredients_quantity_upper_limit",
            "ingredients",
            type_="check",
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )
