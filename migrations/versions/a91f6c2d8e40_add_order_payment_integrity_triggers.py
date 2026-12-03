
"""Add order and payment integrity triggers.

Revision ID: a91f6c2d8e40
Revises: c81336aedac0
"""

from alembic import op


revision = "a91f6c2d8e40"
down_revision = "c81336aedac0"
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        # Orders: INSERT
        op.execute("""
            CREATE TRIGGER trg_orders_integrity_insert
            BEFORE INSERT ON orders
            FOR EACH ROW
            WHEN
                NEW.status NOT IN (
                    'NEW', 'ACCEPTED', 'PREPARING',
                    'READY', 'COLLECTED', 'CANCELLED'
                )
                OR NEW.payment_status NOT IN (
                    'PENDING', 'PAID', 'REFUNDED'
                )
                OR NEW.total_amount <= 0
            BEGIN
                SELECT RAISE(ABORT, 'Invalid order data');
            END;
        """)

        # Orders: UPDATE
        op.execute("""
            CREATE TRIGGER trg_orders_integrity_update
            BEFORE UPDATE ON orders
            FOR EACH ROW
            WHEN
                NEW.status NOT IN (
                    'NEW', 'ACCEPTED', 'PREPARING',
                    'READY', 'COLLECTED', 'CANCELLED'
                )
                OR NEW.payment_status NOT IN (
                    'PENDING', 'PAID', 'REFUNDED'
                )
                OR NEW.total_amount <= 0
            BEGIN
                SELECT RAISE(ABORT, 'Invalid order data');
            END;
        """)

        # Order items: INSERT
        op.execute("""
            CREATE TRIGGER trg_order_items_integrity_insert
            BEFORE INSERT ON order_items
            FOR EACH ROW
            WHEN
                NEW.quantity <= 0
                OR NEW.unit_price < 0
                OR NEW.subtotal < 0
            BEGIN
                SELECT RAISE(ABORT, 'Invalid order item data');
            END;
        """)

        # Order items: UPDATE
        op.execute("""
            CREATE TRIGGER trg_order_items_integrity_update
            BEFORE UPDATE ON order_items
            FOR EACH ROW
            WHEN
                NEW.quantity <= 0
                OR NEW.unit_price < 0
                OR NEW.subtotal < 0
            BEGIN
                SELECT RAISE(ABORT, 'Invalid order item data');
            END;
        """)

        # Payments: INSERT
        op.execute("""
            CREATE TRIGGER trg_payments_integrity_insert
            BEFORE INSERT ON payments
            FOR EACH ROW
            WHEN
                NEW.amount <= 0
                OR NEW.method NOT IN ('CASH', 'CARD')
                OR NEW.status NOT IN ('PENDING', 'PAID')
            BEGIN
                SELECT RAISE(ABORT, 'Invalid payment data');
            END;
        """)

        # Payments: UPDATE
        op.execute("""
            CREATE TRIGGER trg_payments_integrity_update
            BEFORE UPDATE ON payments
            FOR EACH ROW
            WHEN
                NEW.amount <= 0
                OR NEW.method NOT IN ('CASH', 'CARD')
                OR NEW.status NOT IN ('PENDING', 'PAID')
            BEGIN
                SELECT RAISE(ABORT, 'Invalid payment data');
            END;
        """)

    elif bind.dialect.name == "postgresql":
        # Orders
        op.create_check_constraint(
            "ck_orders_valid_status",
            "orders",
            "status IN ('NEW', 'ACCEPTED', 'PREPARING', 'READY', 'COLLECTED', 'CANCELLED')",
        )
        op.create_check_constraint(
            "ck_orders_valid_payment_status",
            "orders",
            "payment_status IN ('PENDING', 'PAID', 'REFUNDED')",
        )
        op.create_check_constraint(
            "ck_orders_positive_total",
            "orders",
            "total_amount > 0",
        )

        # Order items
        op.create_check_constraint(
            "ck_order_items_positive_quantity",
            "order_items",
            "quantity > 0",
        )
        op.create_check_constraint(
            "ck_order_items_nonnegative_unit_price",
            "order_items",
            "unit_price >= 0",
        )
        op.create_check_constraint(
            "ck_order_items_nonnegative_subtotal",
            "order_items",
            "subtotal >= 0",
        )

        # Payments
        op.create_check_constraint(
            "ck_payments_positive_amount",
            "payments",
            "amount > 0",
        )
        op.create_check_constraint(
            "ck_payments_valid_method",
            "payments",
            "method IN ('CASH', 'CARD')",
        )
        op.create_check_constraint(
            "ck_payments_valid_status",
            "payments",
            "status IN ('PENDING', 'PAID')",
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )


def downgrade():
    bind = op.get_bind()

    if bind.dialect.name == "sqlite":
        op.execute("DROP TRIGGER IF EXISTS trg_payments_integrity_update")
        op.execute("DROP TRIGGER IF EXISTS trg_payments_integrity_insert")

        op.execute("DROP TRIGGER IF EXISTS trg_order_items_integrity_update")
        op.execute("DROP TRIGGER IF EXISTS trg_order_items_integrity_insert")

        op.execute("DROP TRIGGER IF EXISTS trg_orders_integrity_update")
        op.execute("DROP TRIGGER IF EXISTS trg_orders_integrity_insert")

    elif bind.dialect.name == "postgresql":
        op.drop_constraint(
            "ck_payments_valid_status", "payments", type_="check"
        )
        op.drop_constraint(
            "ck_payments_valid_method", "payments", type_="check"
        )
        op.drop_constraint(
            "ck_payments_positive_amount", "payments", type_="check"
        )

        op.drop_constraint(
            "ck_order_items_nonnegative_subtotal",
            "order_items",
            type_="check",
        )
        op.drop_constraint(
            "ck_order_items_nonnegative_unit_price",
            "order_items",
            type_="check",
        )
        op.drop_constraint(
            "ck_order_items_positive_quantity",
            "order_items",
            type_="check",
        )

        op.drop_constraint(
            "ck_orders_positive_total", "orders", type_="check"
        )
        op.drop_constraint(
            "ck_orders_valid_payment_status", "orders", type_="check"
        )
        op.drop_constraint(
            "ck_orders_valid_status", "orders", type_="check"
        )

    else:
        raise RuntimeError(
            f"Unsupported database dialect: {bind.dialect.name}"
        )
