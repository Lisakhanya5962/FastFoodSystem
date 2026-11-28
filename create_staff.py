
from getpass import getpass

from werkzeug.security import generate_password_hash

from app import create_app
from app.extensions import db
from app.models import User


def create_staff():
    app = create_app()

    with app.app_context():
        print("\n=== Create Kitchen Staff Account ===")

        full_name = input("Staff full name: ").strip()
        username = input("Username: ").strip()
        email = input("Email address: ").strip()

        if not full_name or not username or not email:
            print("All fields are required.")
            return

        existing_user = User.query.filter(
            (User.username == username) |
            (User.email == email)
        ).first()

        if existing_user:
            print("Username or email is already registered.")
            return

        password = getpass("Enter password: ")
        confirm = getpass("Confirm password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        if password != confirm:
            print("Passwords do not match.")
            return

        staff = User(
            full_name=full_name,
            username=username,
            email=email,
            password_hash=generate_password_hash(password),
            role=User.Role.KITCHEN_STAFF,
            is_active=True
        )

        try:
            db.session.add(staff)
            db.session.commit()

            print("\nKitchen staff account created successfully!")
            print(f"Username: {username}")
            print(f"Role: {staff.role}")

        except Exception:
            db.session.rollback()
            raise


if __name__ == "__main__":
    create_staff()
