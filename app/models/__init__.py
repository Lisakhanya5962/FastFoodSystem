
from datetime import datetime, timezone
from decimal import Decimal
import secrets

from flask_login import UserMixin

from app.extensions import db


def utc_now():
    return datetime.now(timezone.utc)


class User(UserMixin, db.Model):
    __tablename__ = "users"

    class Role:
        ADMIN = "ADMIN"
        KITCHEN_STAFF = "KITCHEN_STAFF"
        CUSTOMER = "CUSTOMER"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(30), nullable=False, default=Role.KITCHEN_STAFF)
    is_active = db.Column(db.Boolean, default=True, nullable=False)
    reset_token_hash = db.Column(db.String(64), nullable=True)
    reset_token_expires_at = db.Column(
    db.DateTime(timezone=True),
    nullable=True
)
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )


class Category(db.Model):
    __tablename__ = "categories"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), unique=True, nullable=False)
    description = db.Column(db.Text)
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    products = db.relationship("Product", back_populates="category")


class Product(db.Model):
    __tablename__ = "products"

    id = db.Column(db.Integer, primary_key=True)
    category_id = db.Column(
        db.Integer, db.ForeignKey("categories.id"), nullable=False
    )
    name = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    selling_price = db.Column(db.Numeric(10, 2), nullable=False)
    recipe_batch_yield = db.Column(
        db.Integer,
        nullable=False,
        default=1,
        server_default="1"
    )
    stock_tracking_enabled = db.Column(
        db.Boolean,
        nullable=False,
        default=False,
        server_default="0"
    )
    image_filename = db.Column(db.String(255))
    is_available = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )

    category = db.relationship("Category", back_populates="products")


class Customer(db.Model):
    __tablename__ = "customers"

    id = db.Column(db.Integer, primary_key=True)
    full_name = db.Column(db.String(120), nullable=False)
    phone = db.Column(db.String(30), nullable=False, index=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("users.id"),
        unique=True,
        nullable=True,
        index=True
    )

    user = db.relationship(
        "User",
        backref=db.backref("customer", uselist=False)
    )

    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )

    orders = db.relationship("Order", back_populates="customer")


class Order(db.Model):
    __tablename__ = "orders"

    class Status:
        NEW = "NEW"
        ACCEPTED = "ACCEPTED"
        PREPARING = "PREPARING"
        READY = "READY"
        COLLECTED = "COLLECTED"
        CANCELLED = "CANCELLED"

    class PaymentStatus:
        PENDING = "PENDING"
        PAID = "PAID"
        REFUNDED = "REFUNDED"

    __table_args__ = (
        db.CheckConstraint(
            "status IN ('NEW', 'ACCEPTED', 'PREPARING', "
            "'READY', 'COLLECTED', 'CANCELLED')",
            name="ck_orders_valid_status",
        ),
        db.CheckConstraint(
            "payment_status IN ('PENDING', 'PAID', 'REFUNDED')",
            name="ck_orders_valid_payment_status",
        ),
        db.CheckConstraint(
            "total_amount > 0",
            name="ck_orders_positive_total",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_number = db.Column(
        db.String(30), unique=True, nullable=False, index=True
    )
    collection_token = db.Column(
        db.String(64),
        unique=True,
        nullable=False,
        default=lambda: secrets.token_urlsafe(32),
    )
    customer_id = db.Column(
        db.Integer, db.ForeignKey("customers.id"), nullable=False
    )
    accepted_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    status = db.Column(
        db.String(20), nullable=False, default=Status.NEW
    )
    payment_status = db.Column(
        db.String(20), nullable=False, default=PaymentStatus.PENDING
    )
    total_amount = db.Column(
        db.Numeric(10, 2), nullable=False, default=Decimal("0.00")
    )
    notes = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )
    accepted_at = db.Column(db.DateTime(timezone=True))
    preparing_at = db.Column(db.DateTime(timezone=True))
    ready_at = db.Column(db.DateTime(timezone=True))
    collected_at = db.Column(db.DateTime(timezone=True))

    customer = db.relationship("Customer", back_populates="orders")
    items = db.relationship("OrderItem", back_populates="order")
    payment = db.relationship(
        "Payment", back_populates="order", uselist=False
    )


class OrderItem(db.Model):
    __tablename__ = "order_items"

    __table_args__ = (
        db.CheckConstraint(
            "quantity > 0",
            name="ck_order_items_positive_quantity",
        ),
        db.CheckConstraint(
            "unit_price >= 0",
            name="ck_order_items_nonnegative_unit_price",
        ),
        db.CheckConstraint(
            "subtotal >= 0",
            name="ck_order_items_nonnegative_subtotal",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer, db.ForeignKey("orders.id"), nullable=False
    )
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id"), nullable=True
    )
    product_name = db.Column(db.String(150), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    unit_price = db.Column(db.Numeric(10, 2), nullable=False)
    subtotal = db.Column(db.Numeric(10, 2), nullable=False)

    order = db.relationship("Order", back_populates="items")
    product = db.relationship("Product")


class Payment(db.Model):
    __tablename__ = "payments"

    class Method:
        CASH = "CASH"
        CARD = "CARD"

    class Status:
        PENDING = "PENDING"
        PAID = "PAID"

    __table_args__ = (
        db.CheckConstraint(
            "amount > 0",
            name="ck_payments_positive_amount",
        ),
        db.CheckConstraint(
            "method IN ('CASH', 'CARD')",
            name="ck_payments_valid_method",
        ),
        db.CheckConstraint(
            "status IN ('PENDING', 'PAID')",
            name="ck_payments_valid_status",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer, db.ForeignKey("orders.id"),
        unique=True, nullable=False
    )
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    method = db.Column(db.String(20), nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default=Status.PENDING
    )
    paid_at = db.Column(db.DateTime(timezone=True))

    order = db.relationship("Order", back_populates="payment")


class Ingredient(db.Model):
    __tablename__ = "ingredients"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    unit = db.Column(db.String(30), nullable=False)
    quantity_on_hand = db.Column(
        db.Numeric(12, 3), nullable=False, default=Decimal("0")
    )
    reorder_level = db.Column(
        db.Numeric(12, 3), nullable=False, default=Decimal("0")
    )
    is_active = db.Column(db.Boolean, default=True, nullable=False)

    recipes = db.relationship("Recipe", back_populates="ingredient")


class Recipe(db.Model):
    __tablename__ = "recipes"

    id = db.Column(db.Integer, primary_key=True)
    product_id = db.Column(
        db.Integer, db.ForeignKey("products.id"), nullable=False
    )
    ingredient_id = db.Column(
        db.Integer, db.ForeignKey("ingredients.id"), nullable=False
    )
    quantity_required = db.Column(db.Numeric(12, 3), nullable=False)

    product = db.relationship("Product")
    ingredient = db.relationship("Ingredient", back_populates="recipes")

    __table_args__ = (
        db.UniqueConstraint(
            "product_id",
            "ingredient_id",
            name="uq_recipe_product_ingredient",
        ),
    )


class Supplier(db.Model):
    __tablename__ = "suppliers"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(150), nullable=False)
    contact_person = db.Column(db.String(120))
    phone = db.Column(db.String(30))
    email = db.Column(db.String(120))
    is_active = db.Column(db.Boolean, default=True, nullable=False)


class StockPurchase(db.Model):
    __tablename__ = "stock_purchases"

    id = db.Column(db.Integer, primary_key=True)
    supplier_id = db.Column(db.Integer, db.ForeignKey("suppliers.id"))
    invoice_number = db.Column(db.String(100))
    total_amount = db.Column(
        db.Numeric(10, 2), nullable=False, default=Decimal("0")
    )
    purchased_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )

    supplier = db.relationship("Supplier")
    items = db.relationship("PurchaseItem", back_populates="purchase")


class PurchaseItem(db.Model):
    __tablename__ = "purchase_items"

    id = db.Column(db.Integer, primary_key=True)
    purchase_id = db.Column(
        db.Integer, db.ForeignKey("stock_purchases.id"), nullable=False
    )
    ingredient_id = db.Column(
        db.Integer, db.ForeignKey("ingredients.id"), nullable=False
    )
    quantity = db.Column(db.Numeric(12, 3), nullable=False)
    unit_cost = db.Column(db.Numeric(10, 2), nullable=False)

    purchase = db.relationship("StockPurchase", back_populates="items")
    ingredient = db.relationship("Ingredient")


class StockMovement(db.Model):
    __tablename__ = "stock_movements"

    class Type:
        PURCHASE = "PURCHASE"
        SALE = "SALE"
        ADJUSTMENT = "ADJUSTMENT"
        WASTE = "WASTE"
        RETURN = "RETURN"

    id = db.Column(db.Integer, primary_key=True)
    ingredient_id = db.Column(
        db.Integer, db.ForeignKey("ingredients.id"), nullable=False
    )
    movement_type = db.Column(db.String(20), nullable=False)
    quantity = db.Column(db.Numeric(12, 3), nullable=False)
    reference = db.Column(db.String(100))
    notes = db.Column(db.Text)
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )
    created_by = db.Column(db.Integer, db.ForeignKey("users.id"))

    ingredient = db.relationship("Ingredient")
    user = db.relationship("User")


class Expense(db.Model):
    __tablename__ = "expenses"

    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    amount = db.Column(db.Numeric(10, 2), nullable=False)
    expense_date = db.Column(db.Date, nullable=False)
    recorded_by = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )

    user = db.relationship("User")


class Notification(db.Model):
    __tablename__ = "notifications"

    class Status:
        PENDING = "PENDING"
        SENT = "SENT"
        FAILED = "FAILED"

    id = db.Column(db.Integer, primary_key=True)
    order_id = db.Column(
        db.Integer, db.ForeignKey("orders.id"), nullable=False
    )
    channel = db.Column(
        db.String(20), nullable=False, default="WHATSAPP"
    )
    message = db.Column(db.Text, nullable=False)
    status = db.Column(
        db.String(20), nullable=False, default=Status.PENDING
    )
    provider_message_id = db.Column(db.String(150))
    sent_at = db.Column(db.DateTime(timezone=True))
    created_at = db.Column(
        db.DateTime(timezone=True), default=utc_now, nullable=False
    )

    order = db.relationship("Order")


class OrderIngredientConsumption(db.Model):
    __tablename__ = "order_ingredient_consumptions"

    __table_args__ = (
        db.UniqueConstraint(
            "order_item_id",
            "ingredient_id",
            name="uq_order_item_ingredient_consumption",
        ),
        db.CheckConstraint(
            "quantity_consumed > 0",
            name="ck_consumption_quantity_positive",
        ),
        db.CheckConstraint(
            "returned_quantity >= 0",
            name="ck_consumption_returned_nonnegative",
        ),
        db.CheckConstraint(
            "returned_quantity <= quantity_consumed",
            name="ck_consumption_returned_not_exceed_consumed",
        ),
    )

    id = db.Column(db.Integer, primary_key=True)

    order_id = db.Column(
        db.Integer,
        db.ForeignKey("orders.id"),
        nullable=False,
        index=True,
    )

    order_item_id = db.Column(
        db.Integer,
        db.ForeignKey("order_items.id"),
        nullable=False,
    )

    ingredient_id = db.Column(
        db.Integer,
        db.ForeignKey("ingredients.id"),
        nullable=False,
    )

    ingredient_name = db.Column(db.String(120), nullable=False)
    ingredient_unit = db.Column(db.String(30), nullable=False)

    quantity_consumed = db.Column(
        db.Numeric(12, 3),
        nullable=False,
    )

    returned_quantity = db.Column(
        db.Numeric(12, 3),
        nullable=False,
        default=Decimal("0"),
        server_default="0",
    )

    created_at = db.Column(
        db.DateTime(timezone=True),
        default=utc_now,
        nullable=False,
    )

    order = db.relationship("Order")
    order_item = db.relationship("OrderItem")
    ingredient = db.relationship("Ingredient")
