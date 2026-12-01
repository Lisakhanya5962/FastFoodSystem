
from flask import url_for


def test_admin_can_login(client, admin_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")


def test_kitchen_staff_login_redirects_to_kitchen(client, kitchen_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/kitchen/")


def test_invalid_password_is_rejected(client, admin_user):
    response = client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "WrongPassword123!",
        },
    )

    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_inactive_user_cannot_login(client, app, admin_user):
    from app.extensions import db
    from app.models import User

    with app.app_context():
        user = db.session.get(User, admin_user)
        user.is_active = False
        db.session.commit()

    response = client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    assert response.status_code == 200
    assert b"Invalid username or password." in response.data


def test_dashboard_requires_login(client):
    response = client.get("/dashboard")

    assert response.status_code == 302
    assert "/auth/login" in response.headers["Location"]



def test_kitchen_staff_dashboard_redirects_to_kitchen(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/dashboard")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/kitchen/")


def test_kitchen_staff_cannot_access_menu(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/menu/")

    assert response.status_code == 302
    assert response.headers["Location"].endswith("/dashboard")


def test_kitchen_staff_cannot_access_inventory(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/inventory/")

    assert response.status_code == 403


def test_kitchen_staff_cannot_access_purchases(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/inventory/purchases")

    assert response.status_code == 403


def test_admin_can_access_menu(client, admin_user):
    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/menu/")

    assert response.status_code == 200


def test_admin_can_access_inventory(client, admin_user):
    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/inventory/")

    assert response.status_code == 200


def test_kitchen_staff_can_view_orders(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/orders/")

    assert response.status_code == 200


def test_kitchen_staff_cannot_create_orders(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/orders/create")

    assert response.status_code == 403


def test_kitchen_staff_cannot_record_payments(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.post("/orders/1/payment", data={})

    assert response.status_code == 403


def test_admin_can_open_create_order_page(client, admin_user):
    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/orders/create")

    assert response.status_code == 200


def test_kitchen_staff_can_view_order_details(client, kitchen_user):
    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/orders/1")

    assert response.status_code == 404

def test_admin_can_view_orders(client, admin_user):
    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.get("/orders/")

    assert response.status_code == 200


def test_kitchen_staff_can_accept_order(
    client, kitchen_user, app, test_order
):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/status",
        data={"status": "ACCEPTED"},
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)
        assert order.status == Order.Status.ACCEPTED

def test_admin_can_accept_order(
    client, admin_user, app, test_order
):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/status",
        data={"status": "ACCEPTED"},
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)
        assert order.status == Order.Status.ACCEPTED
        assert order.accepted_by == admin_user

def test_unpaid_order_cannot_be_collected(
    client, kitchen_user, app, test_order
):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/status",
        data={"status": "COLLECTED"},
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)
        assert order.status == Order.Status.NEW
        assert order.payment_status == Order.PaymentStatus.PENDING




def test_order_status_workflow(client, kitchen_user, app, test_order):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    transitions = [
        "ACCEPTED",
        "PREPARING",
        "READY",
    ]

    for status in transitions:
        response = client.post(
            f"/orders/{test_order}/status",
            data={"status": status},
        )
        assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)

        assert order.status == Order.Status.READY
        assert order.accepted_at is not None
        assert order.preparing_at is not None
        assert order.ready_at is not None



def test_invalid_order_status_transition_is_rejected(
    client, kitchen_user, app, test_order
):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testkitchen",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/status",
        data={"status": "READY"},
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)
        assert order.status == Order.Status.NEW
        assert order.ready_at is None
def test_admin_can_record_payment(
    client, admin_user, app, test_order
):
    from app.extensions import db
    from app.models import Order, Payment

    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/payment",
        data={
            "method": "CASH",
            "amount": "50.00",
        },
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)

        assert order.payment_status == Order.PaymentStatus.PAID
        assert order.payment is not None
        assert order.payment.amount == 50
        assert order.payment.method == Payment.Method.CASH
        assert order.payment.status == Payment.Status.PAID



def test_admin_can_cancel_new_order(
    client, admin_user, app, test_order
):
    from app.extensions import db
    from app.models import Order

    client.post(
        "/auth/login",
        data={
            "username": "testadmin",
            "password": "TestPassword123!",
        },
    )

    response = client.post(
        f"/orders/{test_order}/status",
        data={"status": "CANCELLED"},
    )

    assert response.status_code == 302

    with app.app_context():
        order = db.session.get(Order, test_order)
        assert order.status == Order.Status.CANCELLED
