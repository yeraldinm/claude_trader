"""Pytest configuration and fixtures for the autonomous trading system."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock
from pathlib import Path
import sys

# Add the parent directory to Python path for imports
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import Settings
from config.database import DatabaseManager


# Test configuration
@pytest.fixture(scope="session")
def test_settings():
    """Create test settings."""
    return Settings(
        environment="testing",
        debug=True,
        alpaca_api_key="test_key",
        alpaca_secret_key="test_secret",
        anthropic_api_key="test_anthropic_key",
        alpha_vantage_api_key="test_av_key",
        database_url="sqlite:///:memory:",
        redis_url="redis://localhost:6379/15",
        webhook_passphrase="test_passphrase",
        jwt_secret_key="test_jwt_secret"
    )


@pytest.fixture(scope="session")
def test_database_manager():
    """Create test database manager."""
    manager = DatabaseManager()
    # Use in-memory SQLite for testing
    manager.config.database_url = "sqlite:///:memory:"
    manager.config.async_database_url = "sqlite+aiosqlite:///:memory:"
    return manager


@pytest.fixture(scope="function")
async def test_async_database():
    """Create test async database session."""
    from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession
    from sqlalchemy.orm import sessionmaker
    from src.data.storage.models import Base

    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session() as session:
        yield session

    await engine.dispose()


@pytest.fixture(scope="function")
async def test_database_session():
    """Create test database session."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker, Session
    from src.data.storage.models import Base

    engine = create_engine("sqlite:///:memory:")
    SessionLocal = sessionmaker(bind=engine)

    Base.metadata.create_all(bind=engine)

    with SessionLocal() as session:
        yield session

    engine.dispose()


@pytest.fixture(scope="function")
def mock_alpaca_client():
    """Create mocked Alpaca client."""
    from unittest.mock import Mock

    client = Mock()

    # Mock account
    client.get_account.return_value = Mock(
        id="test_account",
        status="ACTIVE",
        cash="10000.00",
        buying_power="10000.00",
        equity="10000.00",
        portfolio_value="10000.00",
        market_value="0.00",
        unrealized_pnl="0.00"
    )

    # Mock positions
    client.list_positions.return_value = []

    # Mock order submission
    mock_order = Mock()
    mock_order.id = "test_order_123"
    mock_order.symbol = "TEST"
    mock_order.qty = 100
    mock_order.side = "buy"
    mock_order.type = "limit"
    mock_order.time_in_force = "day"
    mock_order.limit_price = 25.50
    mock_order.status = "accepted"
    client.submit_order.return_value = mock_order

    # Mock order status
    mock_filled_order = Mock()
    mock_filled_order.id = "test_order_123"
    mock_filled_order.status = "filled"
    mock_filled_order.filled_qty = 100
    mock_filled_order.filled_avg_price = 25.50
    client.get_order.return_value = mock_filled_order

    return client


@pytest.fixture(scope="function")
def mock_alpha_vantage():
    """Create mocked Alpha Vantage client."""
    from unittest.mock import Mock

    client = Mock()

    # Mock quote data
    client.get_real_time_quote.return_value = {
        "symbol": "TEST",
        "price": 25.50,
        "volume": 1000000,
        "high": 26.00,
        "low": 25.00,
        "change": 0.50,
        "change_percent": "2.00%"
    }

    # Mock historical data
    client.get_daily_prices.return_value = [
        {
            "symbol": "TEST",
            "timestamp": "2024-01-01T00:00:00",
            "open": 25.00,
            "high": 26.00,
            "low": 24.50,
            "close": 25.50,
            "volume": 1000000
        }
    ]

    # Mock fundamentals
    client.get_fundamentals.return_value = {
        "symbol": "TEST",
        "overview": {
            "RevenueGrowth": "15.5",
            "ReturnOnEquity": "18.2",
            "CurrentRatio": "1.8",
            "DebtToEquity": "0.3"
        }
    }

    # Mock technical indicators
    client.get_technical_indicators.return_value = {
        "RSI": {
            "Technical Analysis: RSI": {
                "2024-01-01": {"RSI": "65.0"}
            }
        },
        "MACD": {
            "Technical Analysis: MACD": {
                "2024-01-01": {"MACD": "0.5", "MACD_Signal": "0.3"}
            }
        }
    }

    return client


@pytest.fixture(scope="function")
def mock_anthropic_client():
    """Create mocked Anthropic client."""
    from unittest.mock import Mock

    client = Mock()

    # Mock message creation
    mock_response = Mock()
    mock_response.content = [Mock()]
    mock_response.content[0].text = """
    1. DECISION: BUY
    2. CONFIDENCE: 78
    3. POSITION_SIZE: 8
    4. ENTRY_PRICE: 25.50
    5. TARGET_PRICE: 28.00
    6. STOP_LOSS: 23.00
    7. TIME_HORIZON: 3 months
    8. RATIONALE: Strong fundamentals with technical breakout
    9. RISKS: Market volatility, Earnings risk
    10. CATALYSTS: Product launch, Earnings report
    """

    client.messages.create.return_value = mock_response

    return client


@pytest.fixture(scope="function")
def sample_portfolio_data():
    """Create sample portfolio data for testing."""
    return {
        "positions": [
            {
                "symbol": "AAPL",
                "qty": 100,
                "avg_entry_price": 150.00,
                "market_value": 15500.00,
                "cost_basis": 15000.00,
                "unrealized_pnl": 500.00,
                "unrealized_pnl_percent": 3.33,
                "current_price": 155.00,
                "lastday_price": 152.00,
                "change_today": 3.00,
                "side": "long"
            },
            {
                "symbol": "MSFT",
                "qty": 50,
                "avg_entry_price": 300.00,
                "market_value": 15250.00,
                "cost_basis": 15000.00,
                "unrealized_pnl": 250.00,
                "unrealized_pnl_percent": 1.67,
                "current_price": 305.00,
                "lastday_price": 302.00,
                "change_today": 3.00,
                "side": "long"
            }
        ],
        "account": {
            "cash": "50000.00",
            "buying_power": "60000.00",
            "equity": "80750.00",
            "portfolio_value": "80750.00",
            "market_value": "30750.00",
            "unrealized_pnl": "750.00"
        }
    }


@pytest.fixture(scope="function")
def sample_market_data():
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
            "debt_to_equity": 0.3,
            "insider_ownership": 15.0
        },
        "technicals": {
            "rsi": 65,
            "macd_signal": "BULLISH",
            "price_vs_ma50": 1.05,
            "volume_ratio": 1.2
        }
    }


@pytest.fixture(scope="function")
def sample_ai_decision():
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
        "catalysts": ["Product launch", "Earnings report"],
        "technical_setup": "Breaking above 50-day MA with strong volume",
        "fundamental_thesis": "Strong revenue growth and ROE",
        "portfolio_fit": "Good addition to growth portfolio"
    }


# Async test utilities
class AsyncTestUtils:
    """Utilities for async testing."""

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

    @staticmethod
    async def gather_with_timeout(tasks, timeout: int = 30):
        """Gather tasks with timeout."""
        try:
            return await asyncio.wait_for(asyncio.gather(*tasks), timeout=timeout)
        except asyncio.TimeoutError:
            raise TimeoutError(f"Tasks timed out after {timeout} seconds")


# Pytest configuration
def pytest_configure(config):
    """Configure pytest for the trading system."""
    config.addinivalue_line("markers", "integration: marks tests as integration tests")
    config.addinivalue_line("markers", "unit: marks tests as unit tests")
    config.addinivalue_line("markers", "slow: marks tests as slow running")


def pytest_collection_modifyitems(config, items):
    """Modify test collection."""
    for item in items:
        # Add markers based on file location
        if "integration" in str(item.fspath):
            item.add_marker(pytest.mark.integration)
        elif "unit" in str(item.fspath):
            item.add_marker(pytest.mark.unit)

        # Add slow marker for long-running tests
        if "test_trading" in str(item.fspath):
            item.add_marker(pytest.mark.slow)
