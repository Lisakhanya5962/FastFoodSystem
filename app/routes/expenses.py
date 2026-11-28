
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation

from flask import (
    Blueprint,
    render_template,
    request,
    redirect,
    url_for,
    flash,
    abort,
    current_app
)
from flask_login import login_required, current_user
from sqlalchemy import func
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Expense


logger = logging.getLogger(__name__)


expenses_bp = Blueprint(
    "expenses",
    __name__,
    url_prefix="/expenses"
)


def admin_access_required():
    if current_user.role != "ADMIN":
        abort(403)


@expenses_bp.route("/")
@login_required
def index():
    admin_access_required()

    today = datetime.now().date()
    month_start = today.replace(day=1)

    total_expenses = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0)
    ).scalar()

    today_expenses = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0)
    ).filter(
        Expense.expense_date == today
    ).scalar()

    monthly_expenses = db.session.query(
        func.coalesce(func.sum(Expense.amount), 0)
    ).filter(
        Expense.expense_date >= month_start,
        Expense.expense_date <= today
    ).scalar()

    expense_count = Expense.query.count()

    recent_expenses = Expense.query.order_by(
        Expense.expense_date.desc(),
        Expense.created_at.desc()
    ).limit(10).all()

    return render_template(
        "expenses/index.html",
        total_expenses=total_expenses,
        today_expenses=today_expenses,
        monthly_expenses=monthly_expenses,
        expense_count=expense_count,
        recent_expenses=recent_expenses
    )


@expenses_bp.route("/new", methods=["GET", "POST"])
@login_required
def create():
    admin_access_required()

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        amount_input = request.form.get("amount", "").strip()
        expense_date_input = request.form.get("expense_date", "").strip()

        # Validate expense title
        if not title or len(title) > 150:
            flash(
                "Enter an expense title (maximum 150 characters).",
                "danger"
            )
            return redirect(url_for("expenses.create"))

        # Validate expense amount
        try:
            amount = Decimal(amount_input)

            if not amount.is_finite() or amount <= 0:
                raise InvalidOperation

            if (
                amount.as_tuple().exponent < -2
                or amount > Decimal("99999999.99")
            ):
                raise InvalidOperation

            amount = amount.quantize(Decimal("0.01"))

        except (InvalidOperation, ValueError):
            flash(
                "Enter a valid positive amount with no more than 2 decimal places.",
                "danger"
            )
            return redirect(url_for("expenses.create"))

        # Validate expense date
        try:
            expense_date = datetime.strptime(
                expense_date_input,
                "%Y-%m-%d"
            ).date()

        except ValueError:
            flash(
                "Select a valid expense date.",
                "danger"
            )
            return redirect(url_for("expenses.create"))

        # Create expense record
        expense = Expense(
            title=title,
            description=description or None,
            amount=amount,
            expense_date=expense_date,
            recorded_by=current_user.id
        )

        # Save expense safely
        try:
            db.session.add(expense)
            db.session.commit()

        except SQLAlchemyError:
            db.session.rollback()

            logger.exception(
                "Database error while recording an expense."
            )

            flash(
                "The expense could not be recorded. Please try again.",
                "danger"
            )

            return redirect(url_for("expenses.create"))

        flash(
            "Expense recorded successfully.",
            "success"
        )

        return redirect(url_for("expenses.index"))

    return render_template(
        "expenses/create.html",
        today_date=datetime.now().strftime("%Y-%m-%d")
    )


@expenses_bp.route("/history")
@login_required
def history():
    admin_access_required()

    search = request.args.get("search", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    query = Expense.query

    # Search by expense title
    if search:
        query = query.filter(
            Expense.title.ilike(f"%{search}%")
        )

    # Filter from date
    if start_date:
        try:
            start_date_value = datetime.strptime(
                start_date,
                "%Y-%m-%d"
            ).date()

        except ValueError:
            abort(400)

        query = query.filter(
            Expense.expense_date >= start_date_value
        )

    # Filter to date
    if end_date:
        try:
            end_date_value = datetime.strptime(
                end_date,
                "%Y-%m-%d"
            ).date()

        except ValueError:
            abort(400)

        query = query.filter(
            Expense.expense_date <= end_date_value
        )

    # Validate date range
    if start_date and end_date and start_date > end_date:
        abort(400)

    expenses = query.order_by(
        Expense.expense_date.desc(),
        Expense.created_at.desc()
    ).all()

    total_amount = sum(
        (expense.amount for expense in expenses),
        start=Decimal("0.00")
    )

    return render_template(
        "expenses/history.html",
        expenses=expenses,
        total_amount=total_amount,
        search=search,
        start_date=start_date,
        end_date=end_date
    )
