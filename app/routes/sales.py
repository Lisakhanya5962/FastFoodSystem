
import csv
from io import StringIO
from datetime import datetime, timedelta

from flask import (
    Blueprint,
    render_template,
    abort,
    request,
    Response
)
from flask_login import login_required, current_user
from sqlalchemy import func, case
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Order, Payment


sales_bp = Blueprint("sales", __name__, url_prefix="/sales")


def admin_access_required():
    if current_user.role != "ADMIN":
        abort(403)


@sales_bp.route("/")
@login_required
def index():
    admin_access_required()

    today = datetime.now().date()
    week_start = today - timedelta(days=today.weekday())
    month_start = today.replace(day=1)

    paid_payments = db.session.query(Payment).join(
        Order, Payment.order_id == Order.id
    ).filter(
        Payment.status == "PAID",
        Payment.paid_at.isnot(None),
        Order.payment_status == Order.PaymentStatus.PAID
    )

    today_sales = paid_payments.filter(
        func.date(Payment.paid_at) == today
    ).with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    weekly_sales = paid_payments.filter(
        func.date(Payment.paid_at) >= week_start
    ).with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    monthly_sales = paid_payments.filter(
        func.date(Payment.paid_at) >= month_start
    ).with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    total_sales = paid_payments.with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    cash_sales = paid_payments.filter(
        Payment.method == Payment.Method.CASH
    ).with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    card_sales = paid_payments.filter(
        Payment.method == Payment.Method.CARD
    ).with_entities(
        func.coalesce(func.sum(Payment.amount), 0)
    ).scalar()

    paid_order_count = paid_payments.with_entities(
        func.count(Order.id)
    ).scalar()

    recent_sales = Order.query.join(
        Payment, Payment.order_id == Order.id
    ).options(
        joinedload(Order.customer),
        joinedload(Order.payment)
    ).filter(
        Payment.status == "PAID",
        Payment.paid_at.isnot(None),
        Order.payment_status == Order.PaymentStatus.PAID
    ).order_by(
        Payment.paid_at.desc()
    ).limit(10).all()

    return render_template(
        "sales/index.html",
        today_sales=today_sales,
        weekly_sales=weekly_sales,
        monthly_sales=monthly_sales,
        total_sales=total_sales,
        cash_sales=cash_sales,
        card_sales=card_sales,
        paid_order_count=paid_order_count,
        recent_sales=recent_sales
    )

@sales_bp.route("/transactions")
@login_required
def transactions():
    admin_access_required()

    order_number = request.args.get("order_number", "").strip()
    method = request.args.get("method", "").strip().upper()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    if method not in ("", Payment.Method.CASH, Payment.Method.CARD):
        abort(400)

    query = Order.query.join(
        Payment, Payment.order_id == Order.id
    ).options(
        joinedload(Order.customer),
        joinedload(Order.payment)
    ).filter(
        Order.payment_status == Order.PaymentStatus.PAID,
        Payment.status == "PAID"
    )

    if order_number:
        query = query.filter(
            Order.order_number.ilike(f"%{order_number}%")
        )

    if method:
        query = query.filter(
            Payment.method == method
        )

    if start_date:
        try:
            datetime.strptime(start_date, "%Y-%m-%d")
        except ValueError:
            abort(400)

        query = query.filter(
            func.date(Payment.paid_at) >= start_date
        )

    if end_date:
        try:
            datetime.strptime(end_date, "%Y-%m-%d")
        except ValueError:
            abort(400)

        query = query.filter(
            func.date(Payment.paid_at) <= end_date
        )

    if start_date and end_date and start_date > end_date:
        abort(400)

    transactions = query.order_by(
        Payment.paid_at.desc()
    ).all()

    transaction_total = sum(
        (payment.amount for payment in [
            order.payment for order in transactions
        ]),
        start=0
    )

    return render_template(
        "sales/transactions.html",
        transactions=transactions,
        transaction_total=transaction_total,
        order_number=order_number,
        method=method,
        start_date=start_date,
        end_date=end_date
    )


@sales_bp.route("/reports")
@login_required
def reports():
    admin_access_required()

    today = datetime.now().date()
    month_start = today.replace(day=1)

    start_date = request.args.get(
        "start_date", month_start.strftime("%Y-%m-%d")
    ).strip()

    end_date = request.args.get(
        "end_date", today.strftime("%Y-%m-%d")
    ).strip()

    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    except ValueError:
        abort(400)

    if start > end:
        abort(400)

    report_query = db.session.query(
        func.date(Payment.paid_at).label("sales_date"),

        func.count(Payment.id).label("transaction_count"),

        func.coalesce(
            func.sum(Payment.amount), 0
        ).label("total_sales"),

        func.coalesce(
            func.sum(
                case(
                    (Payment.method == Payment.Method.CASH, Payment.amount),
                    else_=0
                )
            ), 0
        ).label("cash_sales"),

        func.coalesce(
            func.sum(
                case(
                    (Payment.method == Payment.Method.CARD, Payment.amount),
                    else_=0
                )
            ), 0
        ).label("card_sales")

    ).join(
        Order, Payment.order_id == Order.id
    ).filter(
        Payment.status == "PAID",
        Payment.paid_at.isnot(None),
        Order.payment_status == Order.PaymentStatus.PAID,
        func.date(Payment.paid_at) >= start_date,
        func.date(Payment.paid_at) <= end_date
    ).group_by(
        func.date(Payment.paid_at)
    ).order_by(
        func.date(Payment.paid_at).desc()
    )

    daily_reports = report_query.all()

    total_sales = sum(
        (row.total_sales for row in daily_reports),
        start=0
    )

    total_cash = sum(
        (row.cash_sales for row in daily_reports),
        start=0
    )

    total_card = sum(
        (row.card_sales for row in daily_reports),
        start=0
    )

    total_transactions = sum(
        row.transaction_count for row in daily_reports
    )

    return render_template(
        "sales/reports.html",
        daily_reports=daily_reports,
        start_date=start_date,
        end_date=end_date,
        total_sales=total_sales,
        total_cash=total_cash,
        total_card=total_card,
        total_transactions=total_transactions
    )

@sales_bp.route("/reports/export")
@login_required
def export_reports():
    admin_access_required()

    today = datetime.now().date()
    month_start = today.replace(day=1)

    start_date = request.args.get(
        "start_date", month_start.strftime("%Y-%m-%d")
    ).strip()

    end_date = request.args.get(
        "end_date", today.strftime("%Y-%m-%d")
    ).strip()

    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    except ValueError:
        abort(400)

    if start > end:
        abort(400)

    payments = db.session.query(
        Payment,
        Order.order_number
    ).join(
        Order, Payment.order_id == Order.id
    ).filter(
        Payment.status == "PAID",
        Payment.paid_at.isnot(None),
        Order.payment_status == Order.PaymentStatus.PAID,
        func.date(Payment.paid_at) >= start_date,
        func.date(Payment.paid_at) <= end_date
    ).order_by(
        Payment.paid_at.asc()
    ).all()

    output = StringIO()
    writer = csv.writer(output)

    writer.writerow([
        "Payment Date",
        "Order Number",
        "Payment Method",
        "Amount",
        "Payment Status"
    ])

    for payment, order_number in payments:
        writer.writerow([
            payment.paid_at.strftime("%Y-%m-%d %H:%M:%S"),
            order_number,
            payment.method,
            f"{payment.amount:.2f}",
            payment.status
        ])

    filename = f"sales_report_{start_date}_to_{end_date}.csv"

    return Response(
        output.getvalue(),
        mimetype="text/csv",
        headers={
            "Content-Disposition": f"attachment; filename={filename}"
        }
    )