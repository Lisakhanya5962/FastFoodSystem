
from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    current_app,
)
from flask_mail import Message
from app.extensions import db, mail
from flask_login import login_user, logout_user, login_required, current_user
from sqlalchemy import select, or_
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models import User, Customer



from flask import (
    Blueprint,
    render_template,
    redirect,
    url_for,
    flash,
    request,
    current_app,
)

from flask_login import (
    login_user,
    logout_user,
    login_required,
    current_user,
)

from sqlalchemy import select, or_
from werkzeug.security import check_password_hash, generate_password_hash
from flask_mail import Message

from app.extensions import db, mail
from app.models import User, Customer

from app.utils.password_reset import (
    generate_reset_token,
    hash_reset_token,
    reset_token_expiry,
    is_reset_token_expired,
)
auth_bp = Blueprint("auth", __name__, url_prefix="/auth")


def role_redirect(user):
    """Send each account type to its correct starting page."""
    if user.role == User.Role.CUSTOMER:
        return redirect(url_for("customer.dashboard"))

    if user.role == User.Role.KITCHEN_STAFF:
        return redirect(url_for("kitchen.index"))

    return redirect(url_for("dashboard.dashboard"))


@auth_bp.route("/login", methods=["GET", "POST"])
def login():
    if current_user.is_authenticated:
        return role_redirect(current_user)

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = db.session.scalar(
            select(User).where(
                User.username == username,
                User.is_active.is_(True)
            )
        )

        if user and check_password_hash(user.password_hash, password):
            login_user(user)

            # Do not allow customers to redirect into staff/admin pages.
            if user.role == User.Role.CUSTOMER:
                return role_redirect(user)

            next_page = request.args.get("next")

            if (
                next_page
                and next_page.startswith("/")
                and not next_page.startswith("//")
            ):
                return redirect(next_page)

            return role_redirect(user)

        flash("Invalid username or password.", "danger")

    return render_template("auth/login.html")


@auth_bp.route("/register", methods=["GET", "POST"])
def register():
    if current_user.is_authenticated:
        return role_redirect(current_user)

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if not all([full_name, username, email, phone, password, confirm_password]):
            flash("Please complete all fields.", "danger")
            return render_template("auth/register.html")

        if len(full_name) > 120:
            flash("Full name must not exceed 120 characters.", "danger")
            return render_template("auth/register.html")

        if len(username) > 80:
            flash("Username must not exceed 80 characters.", "danger")
            return render_template("auth/register.html")

        if len(email) > 120:
            flash("Email must not exceed 120 characters.", "danger")
            return render_template("auth/register.html")

        if len(phone) > 30:
            flash("Phone number must not exceed 30 characters.", "danger")
            return render_template("auth/register.html")

        if len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
            return render_template("auth/register.html")

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template("auth/register.html")

        existing_user = db.session.scalar(
            select(User).where(
                or_(
                    User.username == username,
                    User.email == email
                )
            )
        )

        if existing_user:
            flash("That username or email address is already registered.", "danger")
            return render_template("auth/register.html")

        try:
            user = User(
                full_name=full_name,
                username=username,
                email=email,
                password_hash=generate_password_hash(password),
                role=User.Role.CUSTOMER,
                is_active=True
            )

            db.session.add(user)
            db.session.flush()

            customer = Customer(
                full_name=full_name,
                phone=phone,
                user_id=user.id
            )

            db.session.add(customer)
            db.session.commit()

            login_user(user)
            flash("Your customer account has been created successfully.", "success")

            return role_redirect(user)

        except Exception:
            db.session.rollback()
            flash("Registration could not be completed. Please try again.", "danger")

    return render_template("auth/register.html")


@auth_bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    flash("You have been logged out successfully.", "success")
    return redirect(url_for("auth.login"))



@auth_bp.route("/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if current_user.is_authenticated:
        return role_redirect(current_user)

    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()

        user = None

        if email and len(email) <= 120:
            user = db.session.scalar(
                select(User).where(
                    User.email == email,
                    User.is_active.is_(True)
                )
            )

        if user:
            token, token_hash = generate_reset_token()

            user.reset_token_hash = token_hash
            user.reset_token_expires_at = reset_token_expiry()

            try:
                db.session.commit()

                reset_url = url_for(
                    "auth.reset_password",
                    token=token,
                    _external=True
                )

                message = Message(
                    subject="FastFoodSystem Password Reset",
                    recipients=[user.email],
                    body=(
                        f"Hello {user.full_name},\n\n"
                        "We received a request to reset your password.\n\n"
                        f"Use this link to reset your password:\n{reset_url}\n\n"
                        "This link expires in 30 minutes and can only "
                        "be used once.\n\n"
                        "If you did not request this change, ignore "
                        "this email.\n\n"
                        "FastFoodSystem"
                    )
                )

                mail.send(message)

            except Exception:
                db.session.rollback()
                current_app.logger.exception(
                    "Password reset email could not be sent."
                )

                # Invalidate the token if email delivery fails.
                try:
                    user = db.session.scalar(
                        select(User).where(User.id == user.id)
                    )
                    if user:
                        user.reset_token_hash = None
                        user.reset_token_expires_at = None
                        db.session.commit()
                except Exception:
                    db.session.rollback()
                    current_app.logger.exception(
                        "Could not invalidate failed password reset token."
                    )

        flash(
            "If an active account exists with that email address, "
            "a password reset link will be sent.",
            "info"
        )

        return redirect(url_for("auth.forgot_password"))

    return render_template("auth/forgot_password.html")




@auth_bp.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password(token):
    token_hash = hash_reset_token(token)

    user = db.session.scalar(
        select(User).where(
            User.reset_token_hash == token_hash,
            User.is_active.is_(True)
        )
    )

    if (
        user is None
        or is_reset_token_expired(user.reset_token_expires_at)
    ):
        flash(
            "This password reset link is invalid or has expired. "
            "Please request a new one.",
            "danger"
        )
        return redirect(url_for("auth.forgot_password"))

    if request.method == "POST":
        password = request.form.get("password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(password) < 8:
            flash(
                "Your password must contain at least 8 characters.",
                "danger"
            )
            return render_template(
                "auth/reset_password.html",
                token=token
            )

        if password != confirm_password:
            flash("Passwords do not match.", "danger")
            return render_template(
                "auth/reset_password.html",
                token=token
            )

        try:
            user.password_hash = generate_password_hash(password)

            # A reset token can only be used once.
            user.reset_token_hash = None
            user.reset_token_expires_at = None

            db.session.commit()

            flash(
                "Your password has been updated successfully. "
                "Please sign in with your new password.",
                "success"
            )

            return redirect(url_for("auth.login"))

        except Exception:
            db.session.rollback()
            current_app.logger.exception(
                "Password reset could not be completed."
            )

            flash(
                "Unable to update your password. Please try again.",
                "danger"
            )

    return render_template(
        "auth/reset_password.html",
        token=token
    )
