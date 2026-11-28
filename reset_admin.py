
from getpass import getpass

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User


def reset_admin_password():
    app = create_app()

    with app.app_context():
        print("\n=== Reset Administrator Password ===")

        username = input("Administrator username: ").strip()

        if not username:
            print("Username is required.")
            return

        admin = User.query.filter_by(
            username=username,
            role=User.Role.ADMIN
        ).first()

        if not admin:
            print("Administrator account not found.")
            return

        password = getpass("Enter your new password: ")
        confirm = getpass("Confirm your new password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm:
            print("Passwords do not match.")
            return

        admin.password_hash = generate_password_hash(password)
        admin.is_active = True

        try:
            db.session.commit()
            print("Administrator password reset successfully!")

        except Exception:
            db.session.rollback()
            print("Password reset failed.")
            raise


if __name__ == "__main__":
    reset_admin_password()
