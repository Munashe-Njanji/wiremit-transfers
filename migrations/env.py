"""Alembic environment configuration.

Reads DATABASE_URL from the environment (via app.config) so migrations can
run against any configured database without editing alembic.ini.

Online mode (default for ``alembic upgrade``) uses the same SQLAlchemy engine
the application uses.  Offline mode (``alembic upgrade --sql``) generates a
plain SQL script without connecting.
"""
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.config import get_settings

# Alembic config object — provides access to alembic.ini values.
config = context.config

# Override sqlalchemy.url from the application settings so we never
# read a URL from alembic.ini (which should not contain credentials).
config.set_main_option("sqlalchemy.url", get_settings().database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Import all models so their metadata is available to autogenerate.
from app.infrastructure.persistence.models.outbox_model import OutboxEventModel  # noqa: F401,E402

from app.infrastructure.persistence.models.base import Base  # noqa: E402
from app.infrastructure.persistence.models.customer_model import CustomerModel  # noqa: F401,E402
from app.infrastructure.persistence.models.recipient_model import RecipientModel  # noqa: F401,E402
from app.infrastructure.persistence.models.transfer_model import TransferModel  # noqa: F401,E402

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generate SQL script without connecting to the database."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations against a live database connection."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
