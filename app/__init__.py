
import os
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask
from flask_login import LoginManager

from config import Config
from app.extensions import db, migrate, csrf, mail


login_manager = LoginManager()


@login_manager.user_loader
def load_user(user_id):
    from app.models import User

    return db.session.get(User, int(user_id))


def create_app(test_config=None):
    load_dotenv()

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    os.makedirs(app.instance_path, exist_ok=True)

    app.config["MAX_CONTENT_LENGTH"] = 3 * 1024 * 1024

    product_upload_folder = os.path.join(
        app.static_folder,
        "uploads",
        "products"
    )

    os.makedirs(product_upload_folder, exist_ok=True)

    if not app.config.get("SQLALCHEMY_DATABASE_URI"):
        database_path = Path(app.instance_path) / "fastfood.db"

        app.config["SQLALCHEMY_DATABASE_URI"] = (
            "sqlite:///" + database_path.as_posix()
        )

    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    mail.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"

    from app import models

    from app.routes.auth import auth_bp
    from app.routes.dashboard import dashboard_bp
    from app.routes.customer import customer_bp
    from app.routes.menu import menu_bp
    from app.routes.orders import orders_bp
    from app.routes.kitchen import kitchen_bp
    from app.routes.sales import sales_bp
    from app.routes.expenses import expenses_bp
    from app.routes.inventory import inventory_bp


    app.register_blueprint(auth_bp)
    app.register_blueprint(dashboard_bp)
    app.register_blueprint(customer_bp)
    app.register_blueprint(menu_bp)
    app.register_blueprint(orders_bp)
    app.register_blueprint(kitchen_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(expenses_bp)
    app.register_blueprint(inventory_bp)



    @app.route("/")
    def home():
        from flask import render_template
        return render_template("home.html")
    return app
