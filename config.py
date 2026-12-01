
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    APP_ENV = os.getenv("APP_ENV", "development").lower()

    DEBUG = APP_ENV == "development"

    SECRET_KEY = os.getenv("SECRET_KEY")

    if not SECRET_KEY:
        if APP_ENV == "production":
            raise RuntimeError(
                "SECRET_KEY must be configured in production."
            )

        SECRET_KEY = "local-development-key-only"

    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or ""

    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Email configuration
    MAIL_SERVER = os.getenv("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USE_TLS = os.getenv("MAIL_USE_TLS", "true").lower() == "true"
    MAIL_USE_SSL = os.getenv("MAIL_USE_SSL", "false").lower() == "true"
    MAIL_USERNAME = os.getenv("MAIL_USERNAME")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD")
    MAIL_DEFAULT_SENDER = os.getenv("MAIL_DEFAULT_SENDER")

    # Password reset configuration
    PASSWORD_RESET_TOKEN_MAX_AGE = 1800
