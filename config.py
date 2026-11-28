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