from logging.config import fileConfig

from alembic import context

from app.database import Base, engine
from app import db_models, user_models


# Pobranie konfiguracji Alembic.
config = context.config

# Konfiguracja logowania.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Udostępnienie Alembicowi wszystkich modeli SQLAlchemy.
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Generowanie migracji bez bezpośredniego połączenia z bazą."""

    context.configure(
        url=engine.url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Wykonywanie migracji z wykorzystaniem istniejącego połączenia."""

    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()