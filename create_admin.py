
from getpass import getpass

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User


def create_admin():
    app = create_app()

    with app.app_context():
        existing_admin = db.session.query(User).filter_by(
            role=User.Role.ADMIN
        ).first()

        if existing_admin:
            print("An administrator account already exists.")
            return

        print("\n=== Create Administrator Account ===")

        full_name = input("Full name: ").strip()
        username = input("Username: ").strip()
        email = input("Email address: ").strip()

        if not full_name or not username or not email:
            print("All fields are required.")
            return

        password = getpass("Password: ")
        confirm_password = getpass("Confirm password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm_password:
            print("Passwords do not match.")
            return

        existing_user = db.session.query(User).filter(
            (User.username == username) |
            (User.email == email)
        ).first()

        if existing_user:
            print("That username or email is already registered.")
            return

        admin = User(
            full_name=full_name,
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role=User.Role.ADMIN,
            is_active=True
        )

        try:
            db.session.add(admin)
            db.session.commit()
            print("\nAdministrator account created successfully!")
            print(f"Username: {username}")
        except Exception:
            db.session.rollback()
            print("Could not create administrator account.")
            raise


if __name__ == "__main__":
    create_admin()
