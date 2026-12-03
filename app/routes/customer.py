
from decimal import Decimal

from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    abort,
)
from flask_login import login_required, current_user
from sqlalchemy import select
from sqlalchemy.orm import selectinload
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import (
    User,
    Customer,
    Category,
    Product,
    Order,
    OrderItem,
)


customer_bp = Blueprint(
    "customer",
    __name__,
    url_prefix="/customer",
)


def customer_required():
    """Ensure the logged-in account is a customer."""
    if (
        not current_user.is_authenticated
        or current_user.role != User.Role.CUSTOMER
    ):
        abort(403)

    customer = db.session.scalar(
        select(Customer).where(
            Customer.user_id == current_user.id
        )
    )

    if customer is None:
        abort(403)

    return customer


@customer_bp.route("/")
@login_required
def dashboard():
    customer = customer_required()

    categories = db.session.scalars(
        select(Category)
        .where(Category.is_active.is_(True))
        .order_by(Category.name)
    ).all()

    products = db.session.scalars(
        select(Product)
        .where(Product.is_available.is_(True))
        .order_by(Product.created_at.desc())
        .limit(8)
    ).all()

    recent_orders = db.session.scalars(
        select(Order)
        .where(Order.customer_id == customer.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
        .limit(5)
    ).all()

    return render_template(
        "customer/dashboard.html",
        customer=customer,
        categories=categories,
        products=products,
        recent_orders=recent_orders,
    )
@customer_bp.route("/menu")
@login_required
def menu():
    customer_required()

    categories = db.session.scalars(
        select(Category).order_by(Category.name)
    ).all()

    products = db.session.scalars(
        select(Product)
        .where(Product.is_available.is_(True))
        .order_by(Product.name)
    ).all()

    return render_template(
        "customer/menu.html",
        categories=categories,
        products=products,
    )


@customer_bp.route("/orders")
@login_required
def order_history():
    customer = customer_required()

    orders = db.session.scalars(
        select(Order)
        .where(Order.customer_id == customer.id)
        .options(selectinload(Order.items))
        .order_by(Order.created_at.desc())
    ).all()

    return render_template(
        "customer/orders.html",
        customer=customer,
        orders=orders,
    )


@customer_bp.route("/orders/<int:order_id>")
@login_required
def view_order(order_id):
    customer = customer_required()

    order = db.session.scalar(
        select(Order)
        .where(
            Order.id == order_id,
            Order.customer_id == customer.id,
        )
        .options(selectinload(Order.items))
    )

    if order is None:
        abort(404)

    return render_template(
        "customer/view_order.html",
        customer=customer,
        order=order,
    )


# ---------------------------------------------------------
# CUSTOMER ACCOUNT
# ---------------------------------------------------------

@customer_bp.route("/account", methods=["GET", "POST"])
@login_required
def account():
    customer = customer_required()

    if request.method == "POST":
        action = request.form.get("action", "").strip()

        if action == "update_profile":
            full_name = request.form.get("full_name", "").strip()
            username = request.form.get("username", "").strip()
            email = request.form.get("email", "").strip().lower()
            phone = request.form.get("phone", "").strip()

            if not all([full_name, username, email, phone]):
                flash("Please complete all profile fields.", "danger")
                return redirect(url_for("customer.account"))

            if len(full_name) > 120:
                flash("Full name must not exceed 120 characters.", "danger")
                return redirect(url_for("customer.account"))

            if len(username) > 80:
                flash("Username must not exceed 80 characters.", "danger")
                return redirect(url_for("customer.account"))

            if len(email) > 120:
                flash("Email must not exceed 120 characters.", "danger")
                return redirect(url_for("customer.account"))

            if len(phone) > 30:
                flash("Phone number must not exceed 30 characters.", "danger")
                return redirect(url_for("customer.account"))

            existing_user = db.session.scalar(
                select(User).where(
                    User.id != current_user.id,
                    (
                        (User.username == username)
                        | (User.email == email)
                    )
                )
            )

            if existing_user:
                flash(
                    "That username or email address is already registered.",
                    "danger",
                )
                return redirect(url_for("customer.account"))

            try:
                current_user.full_name = full_name
                current_user.username = username
                current_user.email = email

                customer.full_name = full_name
                customer.phone = phone

                db.session.commit()
                flash("Your profile has been updated successfully.", "success")

            except Exception:
                db.session.rollback()
                flash("Your profile could not be updated. Please try again.", "danger")

            return redirect(url_for("customer.account"))

        elif action == "change_password":
            current_password = request.form.get("current_password", "")
            new_password = request.form.get("new_password", "")
            confirm_password = request.form.get("confirm_password", "")

            if not current_password or not new_password or not confirm_password:
                flash("Please complete all password fields.", "danger")
                return redirect(url_for("customer.account"))

            if not check_password_hash(
                current_user.password_hash, current_password
            ):
                flash("Your current password is incorrect.", "danger")
                return redirect(url_for("customer.account"))

            if len(new_password) < 8:
                flash("Your new password must contain at least 8 characters.", "danger")
                return redirect(url_for("customer.account"))

            if new_password != confirm_password:
                flash("The new passwords do not match.", "danger")
                return redirect(url_for("customer.account"))

            try:
                current_user.password_hash = generate_password_hash(new_password)
                db.session.commit()
                flash("Your password has been changed successfully.", "success")

            except Exception:
                db.session.rollback()
                flash("Your password could not be changed. Please try again.", "danger")

            return redirect(url_for("customer.account"))

        flash("Invalid account action.", "danger")
        return redirect(url_for("customer.account"))

    return render_template(
        "customer/account.html",
        customer=customer,
    )


# ---------------------------------------------------------
# CUSTOMER CHECKOUT
# ---------------------------------------------------------

@customer_bp.route("/checkout", methods=["POST"])
@login_required
def checkout():
    customer = customer_required()

    product_ids = request.form.getlist("product_id[]")
    quantities = request.form.getlist("quantity[]")

    if not product_ids or len(product_ids) != len(quantities):
        flash("Please add at least one valid product.", "danger")
        return redirect(url_for("customer.menu"))

    if len(product_ids) > 30:
        flash("An order cannot contain more than 30 product lines.", "danger")
        return redirect(url_for("customer.menu"))

    order_lines = []

    for product_id_value, quantity_value in zip(product_ids, quantities):
        try:
            product_id = int(product_id_value)
            quantity = int(quantity_value)
        except (TypeError, ValueError):
            flash("Invalid product or quantity.", "danger")
            return redirect(url_for("customer.menu"))

        if product_id <= 0 or not 1 <= quantity <= 999:
            flash("Product quantities must be between 1 and 999.", "danger")
            return redirect(url_for("customer.menu"))

        order_lines.append((product_id, quantity))

    requested_ids = {product_id for product_id, quantity in order_lines}

    products = db.session.scalars(
        select(Product).where(
            Product.id.in_(requested_ids),
            Product.is_available.is_(True),
        )
    ).all()

    product_map = {product.id: product for product in products}

    if len(product_map) != len(requested_ids):
        flash("One or more selected products are unavailable.", "danger")
        return redirect(url_for("customer.menu"))

    order_total = Decimal("0.00")
    prepared_items = []

    for product_id, quantity in order_lines:
        product = product_map[product_id]

        unit_price = Decimal(str(product.selling_price))

        if not unit_price.is_finite() or unit_price <= Decimal("0.00"):
            flash("A product has an invalid selling price.", "danger")
            return redirect(url_for("customer.menu"))

        subtotal = unit_price * quantity
        order_total += subtotal

        prepared_items.append({
            "product_id": product.id,
            "product_name": product.name,
            "quantity": quantity,
            "unit_price": unit_price,
            "subtotal": subtotal,
        })

    order_total = order_total.quantize(Decimal("0.01"))

    if order_total <= Decimal("0.00") or order_total > Decimal("99999999.99"):
        flash("The order total is invalid.", "danger")
        return redirect(url_for("customer.menu"))

    notes = request.form.get("notes", "").strip()

    if len(notes) > 1000:
        flash("Order notes cannot exceed 1000 characters.", "danger")
        return redirect(url_for("customer.menu"))

    try:
        from app.routes.orders import generate_order_number

        order = Order(
            order_number=generate_order_number(),
            customer_id=customer.id,
            status=Order.Status.NEW,
            payment_status=Order.PaymentStatus.PENDING,
            total_amount=order_total,
            notes=notes or None,
        )

        db.session.add(order)
        db.session.flush()

        for item_data in prepared_items:
            db.session.add(
                OrderItem(
                    order_id=order.id,
                    product_id=item_data["product_id"],
                    product_name=item_data["product_name"],
                    quantity=item_data["quantity"],
                    unit_price=item_data["unit_price"],
                    subtotal=item_data["subtotal"],
                )
            )

        db.session.commit()

        flash("Your order has been placed successfully.", "success")

        return redirect(
            url_for("customer.view_order", order_id=order.id)
        )

    except Exception:
        db.session.rollback()

        from flask import current_app
        current_app.logger.exception("Customer checkout failed.")

        flash("Unable to place your order. Please try again.", "danger")
        return redirect(url_for("customer.menu"))
