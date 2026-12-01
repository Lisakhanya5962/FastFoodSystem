
import pytest

from werkzeug.security import generate_password_hash
from decimal import Decimal
from app import create_app
from app.extensions import db
from app.models import Customer, Order, User


@pytest.fixture()
def app(tmp_path):
    """Create a Flask app using an isolated temporary test database."""

    test_database = tmp_path / "fastfood_test.db"

    test_app = create_app({
        "TESTING": True,
        "WTF_CSRF_ENABLED": False,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{test_database.as_posix()}",
        "SECRET_KEY": "pytest-test-secret",
    })

    with test_app.app_context():
        db.create_all()
        yield test_app

        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture()
def client(app):
    """Provide a Flask test client."""

    return app.test_client()


@pytest.fixture()
def admin_user(app):
    """Create a temporary administrator account."""

    with app.app_context():
        user = User(
            full_name="Test Administrator",
            username="testadmin",
            email="testadmin@example.com",
            password_hash=generate_password_hash("TestPassword123!"),
            role=User.Role.ADMIN,
            is_active=True,
        )

        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)

        return user.id


@pytest.fixture()
def kitchen_user(app):
    """Create a temporary kitchen staff account."""

    with app.app_context():
        user = User(
            full_name="Test Kitchen Staff",
            username="testkitchen",
            email="testkitchen@example.com",
            password_hash=generate_password_hash("TestPassword123!"),
            role=User.Role.KITCHEN_STAFF,
            is_active=True,
        )

        db.session.add(user)
        db.session.commit()
        db.session.refresh(user)

        return user.id


@pytest.fixture()
def test_order(app):
    """Create a temporary new order for order-related tests."""

    with app.app_context():
        customer = Customer(
            full_name="Test Customer",
            phone="0712345678",
        )

        db.session.add(customer)
        db.session.flush()

        order = Order(
            order_number="TEST-ORDER-001",
            customer_id=customer.id,
            status=Order.Status.NEW,
            payment_status=Order.PaymentStatus.PENDING,
            total_amount=Decimal("50.00"),
        )

        db.session.add(order)
        db.session.commit()
        db.session.refresh(order)

        return order.id

