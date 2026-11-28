
from flask import Blueprint, render_template, redirect, url_for
from flask_login import login_required, current_user

from app.models import Order, Product, Customer
from app.extensions import db


dashboard_bp = Blueprint("dashboard", __name__)


@dashboard_bp.route("/dashboard")
@login_required
def dashboard():

    # Kitchen staff should use the kitchen dashboard.
    if current_user.role == "KITCHEN_STAFF":
        return redirect(url_for("kitchen.index"))

    total_orders = db.session.query(Order).count()

    pending_orders = db.session.query(Order).filter(
        Order.status == Order.Status.NEW
    ).count()

    preparing_orders = db.session.query(Order).filter(
        Order.status == Order.Status.PREPARING
    ).count()

    ready_orders = db.session.query(Order).filter(
        Order.status == Order.Status.READY
    ).count()

    total_products = db.session.query(Product).count()
    total_customers = db.session.query(Customer).count()

    return render_template(
        "dashboard/index.html",
        current_user=current_user,
        total_orders=total_orders,
        pending_orders=pending_orders,
        preparing_orders=preparing_orders,
        ready_orders=ready_orders,
        total_products=total_products,
        total_customers=total_customers
    )
