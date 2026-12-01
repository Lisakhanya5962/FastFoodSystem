
from sqlalchemy import inspect

from app.extensions import db


def test_home_page_loads(client):
    response = client.get("/")

    assert response.status_code == 200


def test_database_tables_are_created(app):
    inspector = inspect(db.engine)
    tables = inspector.get_table_names()

    expected_tables = {
        "users",
        "products",
        "orders",
        "order_items",
        "ingredients",
        "recipes",
        "stock_movements",
        "order_ingredient_consumptions",
    }

    assert expected_tables.issubset(set(tables))
