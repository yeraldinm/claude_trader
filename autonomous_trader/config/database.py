"""Database configuration and connection management."""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import StaticPool


class DatabaseConfig:
    """Database configuration settings."""

    def __init__(self):
        # Database connection - use settings from main config
        from .settings import settings

        self.database_url = settings.database_url
        self.async_database_url = settings.database_url.replace(
            "postgresql://", "postgresql+asyncpg://"
        )

        # Connection pool settings
        self.pool_size = 20
        self.max_overflow = 30
        self.pool_timeout = 30
        self.pool_recycle = 3600

        # Test database
        self.test_database_url = "postgresql://trader:password@localhost/trading_test_db"


class DatabaseManager:
    """Database connection manager."""

    def __init__(self):
        self.config = DatabaseConfig()
        self._engine = None
        self._async_engine = None
        self._session_factory = None
        self._async_session_factory = None

    @property
    def engine(self):
        """Get SQLAlchemy engine."""
        if self._engine is None:
            self._engine = create_engine(
                self.config.database_url,
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                pool_timeout=self.config.pool_timeout,
                pool_recycle=self.config.pool_recycle,
                echo=False  # Set to True for SQL debugging
            )
        return self._engine

    @property
    def async_engine(self):
        """Get async SQLAlchemy engine."""
        if self._async_engine is None:
            self._async_engine = create_async_engine(
                self.config.async_database_url,
                pool_size=self.config.pool_size,
                max_overflow=self.config.max_overflow,
                pool_timeout=self.config.pool_timeout,
                pool_recycle=self.config.pool_recycle,
                echo=False
            )
        return self._async_engine

    @property
    def session_factory(self):
        """Get SQLAlchemy session factory."""
        if self._session_factory is None:
            self._session_factory = sessionmaker(
                bind=self.engine,
                autocommit=False,
                autoflush=False
            )
        return self._session_factory

    @property
    def async_session_factory(self):
        """Get async SQLAlchemy session factory."""
        if self._async_session_factory is None:
            self._async_session_factory = sessionmaker(
                bind=self.async_engine,
                class_=AsyncSession,
                autocommit=False,
                autoflush=False
            )
        return self._async_session_factory

    def get_session(self) -> Session:
        """Get a database session."""
        return self.session_factory()

    def get_async_session(self) -> AsyncSession:
        """Get an async database session."""
        return self.async_session_factory()

    def create_test_engine(self):
        """Create engine for testing (SQLite in-memory)."""
        return create_engine(
            "sqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            echo=False
        )

    def dispose(self):
        """Dispose of database connections."""
        if self._engine:
            self._engine.dispose()
            self._engine = None

        if self._async_engine:
            # Close async engine connections
            self._async_engine = None


# Global database manager instance
db_manager = DatabaseManager()
