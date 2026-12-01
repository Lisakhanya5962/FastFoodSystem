
"""Add customer user account relationship

Revision ID: e650fd429b1f
Revises: ae2dda3ecf96
"""

from alembic import op

revision = "e650fd429b1f"
down_revision = "ae2dda3ecf96"
branch_labels = None
depends_on = None


def upgrade():
    # Add a nullable foreign key directly to the existing SQLite table.
    op.execute(
        "ALTER TABLE customers "
        "ADD COLUMN user_id INTEGER REFERENCES users(id)"
    )

    # Ensure one customer record per registered user.
    op.create_index(
        "ix_customers_user_id",
        "customers",
        ["user_id"],
        unique=True
    )


def downgrade():
    op.drop_index(
        "ix_customers_user_id",
        table_name="customers"
    )

    op.execute(
        "ALTER TABLE customers DROP COLUMN user_id"
    )
