"""Testing framework for the autonomous trading system."""

import pytest
import asyncio
from typing import Any, Dict
from pathlib import Path

# Test configuration
TEST_CONFIG = {
    "database_url": "sqlite:///:memory:",  # Use in-memory SQLite for tests
    "redis_url": "redis://localhost:6379/15",  # Use test database 15
    "debug": True,
    "testing": True
}

# Test fixtures
@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(scope="function")
async def test_db():
    """Create a test database session."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from src.data.storage.models import Base

    engine = create_async_engine(TEST_CONFIG["database_url"])
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        yield session

    await engine.dispose()


@pytest.fixture(scope="function")
async def test_data_manager():
    """Create a test data manager."""
    from src.data.data_manager import DataManager

    manager = DataManager()
    # Mock the database session
    manager.market_repo = None
    yield manager


@pytest.fixture(scope="function")
async def test_alpaca_client():
    """Create a test Alpaca client with mocked responses."""
    from unittest.mock import Mock, AsyncMock
    from src.trading.alpaca_client import AlpacaTradingClient

    client = AlpacaTradingClient()

    # Mock the REST client
    mock_rest = Mock()
    mock_rest.get_account.return_value = Mock(
        id="test_account",
        status="ACTIVE",
        cash="10000.00",
        buying_power="10000.00",
        equity="10000.00",
        last_equity="10000.00",
        daytrade_count=0,
        pattern_day_trader=False,
        portfolio_value="10000.00",
        market_value="0.00",
        unrealized_pnl="0.00",
        long_market_value="0.00",
        short_market_value="0.00"
    )

    mock_rest.list_positions.return_value = []
    mock_rest.submit_order.return_value = Mock(
        id="test_order_123",
        symbol="TEST",
        qty=100,
        side="buy",
        type="limit",
        time_in_force="day",
        limit_price=25.50,
        status="accepted",
        submitted_at=None,
        filled_at=None,
        filled_qty=0,
        filled_avg_price=None
    )

    client.rest_client = mock_rest
    client.stream_client = None

    yield client


@pytest.fixture(scope="function")
async def test_state_manager():
    """Create a test state manager."""
    from src.core.state_manager import StateManager

    manager = StateManager()
    manager._state_file = ":memory:"  # Don't persist to disk in tests

    yield manager


# Test utilities
class TestUtils:
    """Utility functions for testing."""

    @staticmethod
    def create_sample_portfolio_data() -> Dict[str, Any]:
        """Create sample portfolio data for testing."""
        return {
            "positions": [
                {
                    "symbol": "AAPL",
                    "qty": 100,
                    "avg_entry_price": 150.00,
                    "market_value": 15500.00,
                    "unrealized_pnl": 500.00,
                    "unrealized_pnl_percent": 3.33,
                    "current_price": 155.00
                },
                {
                    "symbol": "MSFT",
                    "qty": 50,
                    "avg_entry_price": 300.00,
                    "market_value": 15250.00,
                    "unrealized_pnl": 250.00,
                    "unrealized_pnl_percent": 1.67,
                    "current_price": 305.00
                }
            ],
            "account": {
                "cash": "50000.00",
                "buying_power": "60000.00",
                "equity": "80750.00"
            }
        }

    @staticmethod
    def create_sample_market_data() -> Dict[str, Any]:
        """Create sample market data for testing."""
        return {
            "symbol": "TEST",
            "price": 25.50,
            "volume": 1000000,
            "high": 26.00,
            "low": 25.00,
            "change": 0.50,
            "change_percent": "2.00%",
            "market_cap": 500000000,
            "fundamentals": {
                "revenue_growth": 15.5,
                "roe": 18.2,
                "current_ratio": 1.8,
                "debt_to_equity": 0.3
            },
            "technicals": {
                "rsi": 65,
                "macd_signal": "BULLISH",
                "price_vs_ma50": 1.05,
                "volume_ratio": 1.2
            }
        }

    @staticmethod
    def create_sample_ai_decision() -> Dict[str, Any]:
        """Create sample AI decision for testing."""
        return {
            "decision_type": "BUY",
            "confidence": 78,
            "position_size": 8,
            "entry_price": 25.50,
            "target_price": 28.00,
            "stop_loss": 23.00,
            "time_horizon": "3 months",
            "rationale": "Strong fundamentals with technical breakout",
            "risks": ["Market volatility", "Earnings risk"],
            "catalysts": ["Product launch", "Earnings report"]
        }

    @staticmethod
    async def wait_for_condition(condition_func, timeout: int = 10):
        """Wait for a condition to be true."""
        import time
        start_time = time.time()

        while time.time() - start_time < timeout:
            if await condition_func():
                return True
            await asyncio.sleep(0.1)

        return False


# Export test configuration
__all__ = [
    "TEST_CONFIG",
    "TestUtils"
]
