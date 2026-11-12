from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# Import all models for autogenerate
from courtpay.models.base import Base

# this is the Alembic Config object, which provides
# access to the values within the .ini file in use.
config = context.config

# Interpret the config file for Python logging.
# This line sets up loggers basically.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# add your model's MetaData object here
# for 'autogenerate' support
target_metadata = Base.metadata

# other values from the config, defined by the needs of env.py,
# can be acquired:
# my_important_option = config.get_main_option("my_important_option")
# ... etc.


def get_url():
    from courtpay.config import settings

    return settings.DATABASE_URL


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode.

    This configures the context with just a URL
    and not an Engine, though an Engine is acceptable
    here as well.  By skipping the Engine creation
    we don't even need a DBAPI to be available.

    Calls to context.execute() here emit the given string to the
    script output.

    """
    url = get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def do_run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=target_metadata)

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """In this scenario we need to create an Engine
    and associate a connection with the context.

    """

    from sqlalchemy import inspect

    connectable = async_engine_from_config(
        {"sqlalchemy.url": get_url()},
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    # Revision 001 alters tables the ORM bootstrap owns; it cannot build the
    # base schema. Probe on its **own** connection: an inspection query here
    # would autobegin a transaction on the migration connection, and Alembic
    # would then run inside a transaction nobody commits (silently losing
    # both the schema changes and the version row).
    async with connectable.connect() as probe:
        if probe.dialect.name == "postgresql":
            has_business_tables = await probe.run_sync(
                lambda sync_conn: inspect(sync_conn).has_table("cash_outs")
            )
        else:
            has_business_tables = True

    if not has_business_tables:
        raise RuntimeError(
            "This database has no application schema yet. Run "
            "`python scripts/setup_db.py` for a fresh database (it "
            "creates the base tables, stamps the head revision and "
            "applies the migration-only indexes/triggers), then use "
            "`alembic upgrade head` for later revisions."
        )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode."""

    import asyncio

    asyncio.run(run_async_migrations())


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
