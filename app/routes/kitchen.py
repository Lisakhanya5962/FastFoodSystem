
from flask import Blueprint, render_template, abort
from flask_login import login_required, current_user
from sqlalchemy import select
from sqlalchemy.orm import joinedload, selectinload

from app.extensions import db
from app.models import Order


kitchen_bp = Blueprint(
    "kitchen",
    __name__,
    url_prefix="/kitchen"
)


def kitchen_access_required():
    allowed_roles = ("ADMIN", "KITCHEN_STAFF")

    if current_user.role not in allowed_roles:
        abort(403)


@kitchen_bp.route("/")
@login_required
def index():
    kitchen_access_required()

    active_statuses = [
        Order.Status.NEW,
        Order.Status.ACCEPTED,
        Order.Status.PREPARING,
        Order.Status.READY,
    ]

    statement = (
        select(Order)
        .options(
            joinedload(Order.customer),
            selectinload(Order.items),
        )
        .where(Order.status.in_(active_statuses))
        .order_by(Order.created_at.asc())
    )

    orders = db.session.scalars(statement).unique().all()

    new_orders = [
        order for order in orders
        if order.status == Order.Status.NEW
    ]

    accepted_orders = [
        order for order in orders
        if order.status == Order.Status.ACCEPTED
    ]

    preparing_orders = [
        order for order in orders
        if order.status == Order.Status.PREPARING
    ]

    ready_orders = [
        order for order in orders
        if order.status == Order.Status.READY
    ]

    return render_template(
        "kitchen/index.html",
        new_orders=new_orders,
        accepted_orders=accepted_orders,
        preparing_orders=preparing_orders,
        ready_orders=ready_orders,
    )
