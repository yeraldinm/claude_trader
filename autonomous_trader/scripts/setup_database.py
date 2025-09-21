#!/usr/bin/env python3
"""Database setup script for the autonomous trading system."""

import asyncio
import os
import sys
from pathlib import Path

# Add the parent directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from sqlalchemy import text, create_engine
from sqlalchemy.ext.asyncio import create_async_engine
from config.database import db_manager
from src.data.storage.models import Base


async def create_tables():
    """Create all database tables."""
    print("Creating database tables...")

    try:
        async with db_manager.async_engine.begin() as conn:
            # Create all tables
            await conn.run_sync(Base.metadata.create_all)
            print("Base tables created successfully!")

            # Try to enable TimescaleDB extension
            try:
                await conn.execute(text("CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;"))
                print("TimescaleDB extension enabled!")

                # Convert market_data to hypertable
                await conn.execute(
                    text("SELECT create_hypertable('market_data', 'timestamp', if_not_exists => TRUE);")
                )
                print("Market data hypertable created!")

            except Exception as e:
                print(f"TimescaleDB setup failed (this is OK): {e}")
                print("Continuing with standard PostgreSQL tables...")

            # Create indexes
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_market_data_symbol_timestamp ON market_data (symbol, timestamp DESC);")
            )
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_market_data_timestamp ON market_data (timestamp DESC);")
            )
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_trading_decisions_symbol ON trading_decisions (symbol);")
            )
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_trading_decisions_decision_time ON trading_decisions (decision_time DESC);")
            )
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_trades_symbol ON trades (symbol);")
            )
            await conn.execute(
                text("CREATE INDEX IF NOT EXISTS idx_trades_execution_time ON trades (execution_time DESC);")
            )

            print("Database tables and indexes created successfully!")

    except Exception as e:
        print(f"Error creating database tables: {e}")
        raise


async def insert_default_data():
    """Insert default configuration data."""
    print("Inserting default configuration data...")

    from src.data.storage.repository import SystemRepository, RiskLimit
    from config.database import db_manager

    async with db_manager.async_session_factory() as session:
        repo = SystemRepository(session)

        # Insert default system configuration
        await repo.set_config(
            "trading_enabled",
            {"value": True, "description": "Whether automated trading is enabled"}
        )

        await repo.set_config(
            "emergency_stop",
            {"value": False, "description": "Emergency stop flag"}
        )

        await repo.set_config(
            "last_backup_time",
            {"value": None, "description": "Timestamp of last database backup"}
        )

        print("Default configuration data inserted!")


async def create_database_if_not_exists():
    """Create database if it doesn't exist."""
    print("Checking database connection...")

    # Get database name from URL
    database_url = os.getenv("DATABASE_URL", "postgresql://trader:password@localhost/trading_db")
    db_name = database_url.split("/")[-1].split("?")[0]

    # Connect to postgres database to create our database
    postgres_url = database_url.replace(db_name, "postgres")

    try:
        # Try to connect to the target database first
        async with db_manager.async_engine.begin() as conn:
            await conn.execute(text("SELECT 1"))
        print(f"Database '{db_name}' already exists!")
    except Exception as e:
        print(f"Database '{db_name}' doesn't exist or connection failed: {e}")
        print("Creating database...")

        # Create database
        import asyncpg
        conn = await asyncpg.connect(postgres_url)
        try:
            await conn.execute(f'CREATE DATABASE {db_name}')
            print(f"Database '{db_name}' created successfully!")
        except asyncpg.DuplicateDatabaseError:
            print(f"Database '{db_name}' already exists!")
        finally:
            await conn.close()


async def main():
    """Main setup function."""
    print("Starting database setup for Autonomous Trading System...")

    try:
        # Create database if it doesn't exist
        await create_database_if_not_exists()

        # Create tables
        await create_tables()

        # Insert default data
        await insert_default_data()

        print("Database setup completed successfully!")
        print("\nNext steps:")
        print("1. Set up your environment variables in .env file")
        print("2. Run 'python scripts/initial_deployment.py' to initialize the system")
        print("3. Start the trading system with 'python -m src.main'")

    except Exception as e:
        print(f"Database setup failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())
