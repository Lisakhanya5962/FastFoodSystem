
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


def downgrade():
    op.execute("DROP TRIGGER IF EXISTS trg_payments_integrity_update")
    op.execute("DROP TRIGGER IF EXISTS trg_payments_integrity_insert")

    op.execute("DROP TRIGGER IF EXISTS trg_order_items_integrity_update")
    op.execute("DROP TRIGGER IF EXISTS trg_order_items_integrity_insert")

    op.execute("DROP TRIGGER IF EXISTS trg_orders_integrity_update")
    op.execute("DROP TRIGGER IF EXISTS trg_orders_integrity_insert")
