
from datetime import datetime, timezone
from decimal import Decimal
import secrets

from flask import (
    Blueprint,
    render_template,
    request,
    abort,
    redirect,
    url_for,
    flash
)

from flask_login import login_required, current_user

from sqlalchemy import select, or_, func
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import Order, Customer, OrderItem, Product, Payment


orders_bp = Blueprint(
    "orders",
    __name__,
    url_prefix="/orders"
)


def staff_access_required():
    """Allow only administrators and kitchen staff."""

    allowed_roles = ("ADMIN", "KITCHEN_STAFF")

    if current_user.role not in allowed_roles:
        abort(403)


def admin_access_required():
    """Allow only administrators."""

    if current_user.role != "ADMIN":
        abort(403)


def utc_now():
    """Return current UTC time."""

    return datetime.now(timezone.utc)


def generate_order_number():
    """Generate a unique order number."""

    while True:
        date_part = datetime.now().strftime("%Y%m%d")
        random_part = secrets.token_hex(3).upper()

        order_number = f"ORD-{date_part}-{random_part}"

        existing_order = db.session.scalar(
            select(Order.id).where(
                Order.order_number == order_number
            )
        )

        if existing_order is None:
            return order_number


def render_create_order_page():
    """Load customers and available products for the order form."""

    customers = db.session.scalars(
        select(Customer).order_by(Customer.full_name.asc())
    ).all()

    products = db.session.scalars(
        select(Product)
        .where(Product.is_available.is_(True))
        .order_by(Product.name.asc())
    ).all()

    return render_template(
        "orders/create.html",
        customers=customers,
        products=products
    )


@orders_bp.route("/")
@login_required
def index():

    staff_access_required()

    search_query = request.args.get("search", "").strip()
    selected_status = request.args.get("status", "").strip()

    statuses = [
        Order.Status.NEW,
        Order.Status.ACCEPTED,
        Order.Status.PREPARING,
        Order.Status.READY,
        Order.Status.COLLECTED,
        Order.Status.CANCELLED
    ]

    stmt = (
        select(Order)
        .join(Order.customer)
        .options(
            joinedload(Order.customer),
            selectinload(Order.items),
            joinedload(Order.payment)
        )
    )

    if search_query:

        search_pattern = f"%{search_query}%"

        stmt = stmt.where(
            or_(
                Order.order_number.ilike(search_pattern),
                Customer.full_name.ilike(search_pattern),
                Customer.phone.ilike(search_pattern)
            )
        )

    if selected_status in statuses:

        stmt = stmt.where(
            Order.status == selected_status
        )

    else:

        selected_status = ""

    stmt = stmt.order_by(
        Order.created_at.desc()
    )

    orders = db.session.scalars(stmt).all()

    total_orders = db.session.scalar(
        select(func.count()).select_from(Order)
    )

    new_orders = db.session.scalar(
        select(func.count()).select_from(Order).where(
            Order.status == Order.Status.NEW
        )
    )

    preparing_orders = db.session.scalar(
        select(func.count()).select_from(Order).where(
            Order.status == Order.Status.PREPARING
        )
    )

    ready_orders = db.session.scalar(
        select(func.count()).select_from(Order).where(
            Order.status == Order.Status.READY
        )
    )

    return render_template(
        "orders/index.html",
        orders=orders,
        statuses=statuses,
        search_query=search_query,
        selected_status=selected_status,
        total_orders=total_orders,
        new_orders=new_orders,
        preparing_orders=preparing_orders,
        ready_orders=ready_orders
    )


@orders_bp.route("/create", methods=["GET", "POST"])
@login_required
def create():

    admin_access_required()

    if request.method == "GET":
        return render_create_order_page()

    # --------------------------------------------------
    # 1. Validate customer
    # --------------------------------------------------

    customer_id = request.form.get("customer_id", "").strip()

    if customer_id:

        try:
            customer_id = int(customer_id)
        except (TypeError, ValueError):

            flash("Please select a valid customer.", "danger")
            return redirect(url_for("orders.create"))

        customer = db.session.get(Customer, customer_id)

        if customer is None:

            flash("The selected customer could not be found.", "danger")
            return redirect(url_for("orders.create"))

    else:

        customer_name = request.form.get(
            "customer_name", ""
        ).strip()

        customer_phone = request.form.get(
            "customer_phone", ""
        ).strip()

        if not customer_name or not customer_phone:

            flash(
                "Enter the new customer's name and phone number.",
                "danger"
            )

            return redirect(url_for("orders.create"))

        if len(customer_name) > 120 or len(customer_phone) > 30:

            flash("Customer details are too long.", "danger")
            return redirect(url_for("orders.create"))

        customer = Customer(
            full_name=customer_name,
            phone=customer_phone
        )

        db.session.add(customer)

    # --------------------------------------------------
    # 2. Validate products and quantities
    # --------------------------------------------------

    product_ids = request.form.getlist("product_id[]")
    quantities = request.form.getlist("quantity[]")

    if not product_ids or len(product_ids) != len(quantities):

        flash(
            "Please add at least one valid product to the order.",
            "danger"
        )

        return redirect(url_for("orders.create"))

    if len(product_ids) > 30:

        flash("An order cannot contain more than 30 product lines.", "danger")
        return redirect(url_for("orders.create"))

    order_lines = []

    for product_id_value, quantity_value in zip(product_ids, quantities):

        try:
            product_id = int(product_id_value)
            quantity = int(quantity_value)

        except (TypeError, ValueError):

            flash("Invalid product or quantity entered.", "danger")
            return redirect(url_for("orders.create"))

        if product_id <= 0 or quantity < 1 or quantity > 999:

            flash("Product quantities must be between 1 and 999.", "danger")
            return redirect(url_for("orders.create"))

        order_lines.append((product_id, quantity))

    # --------------------------------------------------
    # 3. Retrieve available products from the database
    # --------------------------------------------------

    requested_product_ids = {
        product_id for product_id, quantity in order_lines
    }

    available_products = db.session.scalars(
        select(Product).where(
            Product.id.in_(requested_product_ids),
            Product.is_available.is_(True)
        )
    ).all()

    product_map = {
        product.id: product
        for product in available_products
    }

    if len(product_map) != len(requested_product_ids):

        flash(
            "One or more selected products are unavailable or invalid.",
            "danger"
        )

        return redirect(url_for("orders.create"))

    # --------------------------------------------------
    # 4. Calculate order total using database prices
    # --------------------------------------------------

    order_total = Decimal("0.00")
    prepared_items = []

    for product_id, quantity in order_lines:

        product = product_map[product_id]

        unit_price = Decimal(str(product.selling_price))

        if unit_price < Decimal("0.00"):

            flash("A product has an invalid selling price.", "danger")
            return redirect(url_for("orders.create"))

        subtotal = unit_price * quantity

        order_total += subtotal

        prepared_items.append({
            "product_id": product.id,
            "product_name": product.name,
            "quantity": quantity,
            "unit_price": unit_price,
            "subtotal": subtotal
        })

    order_total = order_total.quantize(Decimal("0.01"))

    if order_total > Decimal("99999999.99"):

        flash("The order total exceeds the supported amount.", "danger")
        return redirect(url_for("orders.create"))

    notes = request.form.get("notes", "").strip()

    if len(notes) > 1000:

        flash("Order notes cannot exceed 1000 characters.", "danger")
        return redirect(url_for("orders.create"))

    # --------------------------------------------------
    # 5. Save order and items in one transaction
    # --------------------------------------------------

    try:

        order = Order(
            order_number=generate_order_number(),
            customer=customer,
            status=Order.Status.NEW,
            payment_status=Order.PaymentStatus.PENDING,
            total_amount=order_total,
            notes=notes or None
        )

        db.session.add(order)

        # Save the order first to obtain its database ID.
        db.session.flush()

        for item_data in prepared_items:

            order_item = OrderItem(
                order_id=order.id,
                product_id=item_data["product_id"],
                product_name=item_data["product_name"],
                quantity=item_data["quantity"],
                unit_price=item_data["unit_price"],
                subtotal=item_data["subtotal"]
            )

            db.session.add(order_item)

        db.session.commit()

        flash(
            f"Order {order.order_number} created successfully.",
            "success"
        )

        return redirect(
            url_for("orders.view_order", order_id=order.id)
        )

    except Exception:

        db.session.rollback()

        flash(
            "Unable to create the order. No order changes were saved. Please try again.",
            "danger"
        )

        return redirect(url_for("orders.create"))


@orders_bp.route("/<int:order_id>")
@login_required
def view_order(order_id):

    staff_access_required()

    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .options(
            joinedload(Order.customer),
            selectinload(Order.items).joinedload(OrderItem.product),
            joinedload(Order.payment)
        )
    )

    order = db.session.scalar(stmt)

    if order is None:
        abort(404)

    return render_template(
        "orders/view.html",
        order=order
    )


@orders_bp.route("/<int:order_id>/status", methods=["POST"])
@login_required
def update_status(order_id):

    staff_access_required()

    order = db.session.get(Order, order_id)

    if order is None:
        abort(404)

    new_status = request.form.get("status", "").strip()

    allowed_transitions = {
        Order.Status.NEW: [
            Order.Status.ACCEPTED,
            Order.Status.CANCELLED
        ],

        Order.Status.ACCEPTED: [
            Order.Status.PREPARING,
            Order.Status.CANCELLED
        ],

        Order.Status.PREPARING: [
            Order.Status.READY
        ],

        Order.Status.READY: [
            Order.Status.COLLECTED
        ],

        Order.Status.COLLECTED: [],

        Order.Status.CANCELLED: []
    }

    if new_status not in allowed_transitions.get(order.status, []):

        flash(
            "Invalid order status transition.",
            "danger"
        )

        return redirect(
            url_for("orders.view_order", order_id=order.id)
        )

    # Payment must be confirmed before collection.
    if new_status == Order.Status.COLLECTED:

        if order.payment_status != Order.PaymentStatus.PAID:

            flash(
                "Payment must be recorded before collecting this order.",
                "warning"
            )

            return redirect(
                url_for("orders.view_order", order_id=order.id)
            )

    # Update order status.
    order.status = new_status

    # Record timestamps.
    if new_status == Order.Status.ACCEPTED:

        order.accepted_by = current_user.id
        order.accepted_at = utc_now()

    elif new_status == Order.Status.PREPARING:

        order.preparing_at = utc_now()

    elif new_status == Order.Status.READY:

        order.ready_at = utc_now()

    elif new_status == Order.Status.COLLECTED:

        order.collected_at = utc_now()

    try:

        db.session.commit()

        flash(
            f"Order {order.order_number} updated to {new_status}.",
            "success"
        )

    except Exception:

        db.session.rollback()

        flash(
            "Unable to update the order. Please try again.",
            "danger"
        )

    return redirect(
        url_for("orders.view_order", order_id=order.id)
    )



@orders_bp.route("/<int:order_id>/payment", methods=["POST"])
@login_required
def record_payment(order_id):
    """Record a confirmed cash or card payment."""

    admin_access_required()

    order = db.session.scalar(
        select(Order)
        .where(Order.id == order_id)
        .options(joinedload(Order.payment))
    )

    if order is None:
        abort(404)

    if order.status == Order.Status.CANCELLED:
        flash("Payments cannot be recorded for cancelled orders.", "danger")
        return redirect(url_for("orders.view_order", order_id=order.id))

    if order.payment_status == Order.PaymentStatus.PAID or order.payment:
        flash("A payment has already been recorded for this order.", "warning")
        return redirect(url_for("orders.view_order", order_id=order.id))

    method = request.form.get("method", "").strip().upper()
    amount_input = request.form.get("amount", "").strip()

    if method not in (Payment.Method.CASH, Payment.Method.CARD):
        flash("Please select a valid payment method.", "danger")
        return redirect(url_for("orders.view_order", order_id=order.id))

    try:
        amount = Decimal(amount_input)

        if not amount.is_finite() or amount <= 0:
            raise ValueError

        amount = amount.quantize(Decimal("0.01"))

    except (ValueError, ArithmeticError):
        flash("Please enter a valid payment amount.", "danger")
        return redirect(url_for("orders.view_order", order_id=order.id))

    expected_amount = Decimal(order.total_amount).quantize(Decimal("0.01"))

    if amount != expected_amount:
        flash(
            f"Payment must match the order total of R {expected_amount:.2f}.",
            "danger"
        )
        return redirect(url_for("orders.view_order", order_id=order.id))

    payment = Payment(
        order_id=order.id,
        amount=amount,
        method=method,
        status="PAID",
        paid_at=utc_now()
    )

    order.payment_status = Order.PaymentStatus.PAID

    try:
        db.session.add(payment)
        db.session.commit()

        flash(
            f"Payment of R {amount:.2f} recorded successfully.",
            "success"
        )

    except Exception:
        db.session.rollback()

        flash(
            "Unable to record payment. Please try again.",
            "danger"
        )

    return redirect(url_for("orders.view_order", order_id=order.id))
