import os
import sys
import time
import subprocess
from sqlalchemy import create_engine, text

# Add the parent directory to sys.path so we can import courtpay.config
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def wait_for_db(url: str, timeout: int = 60):
    """Wait for database to be ready."""
    print(f"Waiting for database at {url.split('@')[-1]}...")

    # Use sync engine for readiness check
    sync_url = url.replace("postgresql+asyncpg://", "postgresql://")
    # If the sync driver is not installed (like psycopg), we can try a simple socket check or
    # just assume the async driver might not work with sync create_engine without 'psycopg' or 'psycopg2'.
    # Actually, SQLAlchemy 2.0 + asyncpg URL requires +asyncpg.
    # We'll use a more generic approach if needed, but let's try the sync replacement first.

    # Alternatively, use check_output with pg_isready if available in container

    start_time = time.time()
    while time.time() - start_time < timeout:
        try:
            # We use subprocess pg_isready if possible as it's very reliable
            # But let's stick to Python for portability if pg_isready is missing
            try:
                # Try to connect with sync engine (requires psycopg installed)
                engine = create_engine(sync_url)
                with engine.connect() as conn:
                    conn.execute(text("SELECT 1"))
                print("Database is ready!")
                return True
            except Exception:
                # Fallback to a simple socket check if sqlalchemy fails due to missing driver
                import socket
                from urllib.parse import urlparse

                parsed = urlparse(url.replace("postgresql+asyncpg://", "http://"))
                host = parsed.hostname
                port = parsed.port or 5432

                with socket.create_connection((host, port), timeout=2):
                    print(f"Database port {port} is open!")
                    # Give it a second to actually be ready for queries
                    time.sleep(1)
                    return True
        except Exception:
            pass

        print("Waiting for database connection...")
        time.sleep(2)
    return False


def run_migrations(command="upgrade"):
    """Run alembic migrations."""
    print(f"Running alembic {command}...")
    # Set PYTHONPATH to current directory so alembic can find 'courtpay'
    env = os.environ.copy()
    env["PYTHONPATH"] = os.getcwd()

    cmd = ["alembic", "-c", "alembic.ini", command, "head"]
    result = subprocess.run(cmd, capture_output=True, text=True, env=env)
    print(result.stdout)
    if result.returncode != 0:
        print(f"Error running alembic {command}:\n{result.stderr}")
        sys.exit(1)
    print(f"Alembic {command} complete.")


async def setup_base_tables(url: str):
    """Create all tables from SQLAlchemy metadata."""
    print("Creating base tables from metadata...")
    from sqlalchemy.ext.asyncio import create_async_engine
    from courtpay.models.base import Base
    import courtpay.models  # noqa: F401 - ensure all models are imported and registered

    engine = create_async_engine(url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()
    print("Base tables created.")


async def apply_schema_invariants(url: str):
    """Apply the PostgreSQL objects that live outside the ORM metadata.

    ``create_all`` builds tables but not the partial unique index that keeps
    one pending settlement batch per pair, nor the notification trigger. A
    fresh database would otherwise claim (via ``stamp head``) to be fully
    migrated while missing both.
    """
    from sqlalchemy.ext.asyncio import create_async_engine

    from courtpay.schema_invariants import invariant_statements

    print("Applying schema invariants (indexes/triggers)...")
    engine = create_async_engine(url)
    try:
        async with engine.begin() as conn:
            for statement in invariant_statements():
                await conn.execute(text(statement))
    finally:
        await engine.dispose()
    print("Schema invariants applied.")


async def _is_fresh_db(url: str) -> bool:
    """Check if the database is fresh (no alembic_version table)."""
    from sqlalchemy.ext.asyncio import create_async_engine

    engine = create_async_engine(url)
    try:
        async with engine.connect() as conn:
            result = await conn.execute(
                text(
                    "SELECT 1 FROM information_schema.tables "
                    "WHERE table_name = 'alembic_version'"
                )
            )
            return result.fetchone() is None
    except Exception as e:
        print(f"Could not check alembic_version: {e}")
        return True
    finally:
        await engine.dispose()


if __name__ == "__main__":
    import asyncio

    try:
        from courtpay.config import settings

        db_url = settings.DATABASE_URL
    except ImportError:
        db_url = os.getenv("DATABASE_URL")

    if not db_url:
        print("Error: DATABASE_URL not found in settings or environment.")
        sys.exit(1)

    if wait_for_db(db_url):
        # Check if alembic_version table exists (i.e. DB was previously initialized)
        is_fresh = asyncio.run(_is_fresh_db(db_url))

        if is_fresh:
            print("Fresh database detected — creating tables and stamping...")
            asyncio.run(setup_base_tables(db_url))
            run_migrations("stamp")
            # `stamp` records the revision without executing it, so the raw
            # DDL owned by migrations 029/033 has to be applied explicitly.
            asyncio.run(apply_schema_invariants(db_url))
        else:
            print("Existing database detected — running alembic upgrade head...")
            run_migrations("upgrade")
    else:
        print("Database connection timed out.")
        sys.exit(1)
