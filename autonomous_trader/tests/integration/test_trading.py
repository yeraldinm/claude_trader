"""Integration tests for trading components."""

import pytest
import asyncio
from unittest.mock import Mock, AsyncMock, patch
from decimal import Decimal

from src.trading.alpaca_client import AlpacaTradingClient, AlpacaTradingManager
from src.trading.portfolio_manager import PortfolioManager
from src.trading.risk_manager import RiskManager
from src.data.data_manager import DataManager
from tests import TestUtils


class TestAlpacaClient:
    """Test Alpaca client integration."""

    @pytest.mark.asyncio
    async def test_client_initialization(self, test_alpaca_client):
        """Test client initialization."""
        client = test_alpaca_client

        # Test that client was initialized with mocks
        assert client.rest_client is not None
        assert hasattr(client.rest_client, 'get_account')

    @pytest.mark.asyncio
    async def test_get_account_info(self, test_alpaca_client):
        """Test getting account information."""
        client = test_alpaca_client

        account_info = await client.get_account_info()

        assert account_info
        assert 'id' in account_info
        assert 'cash' in account_info
        assert 'portfolio_value' in account_info

    @pytest.mark.asyncio
    async def test_get_positions_empty(self, test_alpaca_client):
        """Test getting positions when none exist."""
        client = test_alpaca_client

        positions = await client.get_positions()

        assert isinstance(positions, list)
        assert len(positions) == 0

    @pytest.mark.asyncio
    async def test_submit_order(self, test_alpaca_client):
        """Test order submission."""
        client = test_alpaca_client

        order = await client.submit_order(
            symbol="AAPL",
            qty=100,
            side="buy",
            order_type="limit",
            limit_price=150.0
        )

        assert order
        assert order['id'] == "test_order_123"
        assert order['symbol'] == "AAPL"
        assert order['qty'] == 100
        assert order['side'] == "buy"

    @pytest.mark.asyncio
    async def test_order_status(self, test_alpaca_client):
        """Test order status retrieval."""
        client = test_alpaca_client

        # Mock order status response
        mock_order = Mock()
        mock_order.id = "test_order_123"
        mock_order.status = "filled"
        mock_order.filled_qty = 100
        mock_order.filled_avg_price = 150.0

        client.rest_client.get_order.return_value = mock_order

        status = await client.get_order_status("test_order_123")

        assert status
        assert status['id'] == "test_order_123"
        assert status['status'] == "filled"
        assert status['filled_qty'] == 100

    @pytest.mark.asyncio
    async def test_cancel_order(self, test_alpaca_client):
        """Test order cancellation."""
        client = test_alpaca_client

        result = await client.cancel_order("test_order_123")

        assert result == True
        client.rest_client.cancel_order.assert_called_once_with("test_order_123")


class TestPortfolioManager:
    """Test portfolio manager integration."""

    @pytest.mark.asyncio
    async def test_portfolio_context_creation(self):
        """Test portfolio context creation."""
        manager = PortfolioManager()

        # Mock Alpaca client
        manager.alpaca_client = Mock()
        manager.alpaca_client.get_positions.return_value = []
        manager.alpaca_client.get_account_info.return_value = {
            "portfolio_value": "10000.00",
            "cash": "10000.00"
        }

        context = await manager.get_portfolio_context()

        assert context
        assert 'total_value' in context
        assert 'positions' in context
        assert 'account' in context

    @pytest.mark.asyncio
    async def test_portfolio_rebalancing_calculation(self):
        """Test portfolio rebalancing calculations."""
        manager = PortfolioManager()

        # Mock positions
        positions = [
            {
                "symbol": "AAPL",
                "qty": 100,
                "market_value": 15000.00,
                "current_price": 150.00
            },
            {
                "symbol": "MSFT",
                "qty": 50,
                "market_value": 15250.00,
                "current_price": 305.00
            }
        ]

        portfolio_context = {
            "total_value": 30250.00,
            "positions": positions
        }

        # Test target allocation calculation
        targets = await manager._calculate_target_allocations(positions, portfolio_context)

        assert targets
        assert "AAPL" in targets
        assert "MSFT" in targets
        assert targets["AAPL"]["target_weight"] > 0
        assert targets["MSFT"]["target_weight"] > 0

    @pytest.mark.asyncio
    async def test_risk_metrics_calculation(self):
        """Test risk metrics calculation."""
        manager = PortfolioManager()

        positions = TestUtils.create_sample_portfolio_data()["positions"]

        risk_metrics = await manager._calculate_risk_metrics(positions)

        assert risk_metrics
        assert "current_drawdown" in risk_metrics
        assert "daily_pnl" in risk_metrics
        assert "volatility" in risk_metrics

    @pytest.mark.asyncio
    async def test_portfolio_optimization(self):
        """Test portfolio optimization."""
        manager = PortfolioManager()

        symbols = ["AAPL", "MSFT", "GOOGL", "TSLA"]

        # Test equal weight optimization
        allocation = await manager.optimize_portfolio_allocation(symbols, "equal_weight")

        assert allocation
        assert len(allocation) == len(symbols)
        assert all(0 < weight <= 0.15 for weight in allocation.values())  # Max 15% per position


class TestRiskManager:
    """Test risk manager integration."""

    @pytest.mark.asyncio
    async def test_trade_validation(self):
        """Test trade request validation."""
        manager = RiskManager()

        # Mock portfolio manager
        manager.portfolio_manager = Mock()
        manager.portfolio_manager.get_portfolio_context.return_value = {
            "total_value": 10000,
            "cash_balance": 5000,
            "positions": [],
            "risk_metrics": {
                "current_drawdown": 0.05,
                "daily_pnl": -100,
                "volatility": 0.1
            }
        }

        # Test valid trade
        validation = await manager.validate_trade_request(
            symbol="AAPL",
            quantity=50,
            side="buy",
            price=150.0
        )

        assert validation
        assert "approved" in validation
        assert "risk_score" in validation
        assert "checks" in validation

    @pytest.mark.asyncio
    async def test_position_size_check(self):
        """Test position size validation."""
        manager = RiskManager()

        # Test position size check
        check = manager._check_position_size(2000, 10000)  # $2000 trade, $10000 portfolio

        assert check["passed"] == True  # Should pass as it's under 15% limit
        assert check["current"] == 0.2  # 20% position size
        assert check["limit"] == 0.15   # 15% limit

    @pytest.mark.asyncio
    async def test_portfolio_risk_check(self):
        """Test portfolio risk validation."""
        manager = RiskManager()

        portfolio_context = {
            "total_value": 10000,
            "risk_metrics": {
                "volatility": 0.1,
                "current_drawdown": 0.05
            }
        }

        check = manager._check_portfolio_risk(1500, portfolio_context)

        assert check["passed"] == True  # Should pass as it's under 20% limit
        assert check["current"] > 0     # Should have some calculated risk
        assert check["limit"] == 0.2    # 20% max portfolio risk

    @pytest.mark.asyncio
    async def test_daily_loss_check(self):
        """Test daily loss limit validation."""
        manager = RiskManager()

        portfolio_context = {
            "total_value": 10000,
            "risk_metrics": {
                "daily_pnl": -400  # $400 loss
            }
        }

        check = manager._check_daily_loss_limit(portfolio_context)

        assert check["passed"] == True  # Should pass as it's under 5% limit
        assert check["current"] == 0.04  # 4% loss
        assert check["limit"] == 0.05    # 5% daily loss limit

    @pytest.mark.asyncio
    async def test_risk_score_calculation(self):
        """Test overall risk score calculation."""
        manager = RiskManager()

        checks = {
            "position_size": {"passed": True, "current": 0.1, "limit": 0.15},
            "portfolio_risk": {"passed": True, "current": 0.15, "limit": 0.2},
            "daily_loss": {"passed": True, "current": 0.03, "limit": 0.05}
        }

        risk_score = manager._calculate_risk_score(checks)

        assert 0 <= risk_score <= 100
        assert risk_score < 50  # Should be relatively low since all checks pass

    @pytest.mark.asyncio
    async def test_risk_report_generation(self):
        """Test risk report generation."""
        manager = RiskManager()

        # Mock portfolio manager
        manager.portfolio_manager = Mock()
        manager.portfolio_manager.get_portfolio_context.return_value = {
            "total_value": 10000,
            "positions": TestUtils.create_sample_portfolio_data()["positions"],
            "risk_metrics": {
                "current_drawdown": 0.02,
                "daily_pnl": 100,
                "volatility": 0.05
            }
        }

        report = await manager.get_risk_report()

        assert report
        assert "summary" in report
        assert "current_limits" in report
        assert "portfolio_metrics" in report
        assert "recommendations" in report


class TestDataManager:
    """Test data manager integration."""

    @pytest.mark.asyncio
    async def test_data_manager_initialization(self, test_data_manager):
        """Test data manager initialization."""
        manager = test_data_manager

        # Mock database session
        mock_session = Mock()
        await manager.initialize(mock_session)

        assert manager.market_repo is None  # Should be None in test

    @pytest.mark.asyncio
    async def test_comprehensive_market_data(self, test_data_manager):
        """Test comprehensive market data retrieval."""
        manager = test_data_manager

        # Mock the Alpha Vantage client
        with patch.object(manager.alpha_vantage, 'get_enhanced_quote') as mock_quote:
            mock_quote.return_value = TestUtils.create_sample_market_data()

            data = await manager.get_comprehensive_market_data("TEST")

            assert data
            assert data["symbol"] == "TEST"
            assert "quote" in data
            assert "timestamp" in data

    @pytest.mark.asyncio
    async def test_batch_quotes(self, test_data_manager):
        """Test batch quote retrieval."""
        manager = test_data_manager

        symbols = ["AAPL", "MSFT", "GOOGL"]

        # Mock the batch quotes method
        with patch.object(manager.alpha_vantage, 'get_batch_quotes') as mock_batch:
            mock_batch.return_value = {
                "AAPL": {"price": 150.0, "volume": 1000000},
                "MSFT": {"price": 300.0, "volume": 500000}
            }

            batch_data = await manager.get_batch_market_data(symbols)

            assert batch_data
            assert "AAPL" in batch_data
            assert "MSFT" in batch_data
            assert len(batch_data) == 2


class TestSystemIntegration:
    """Test full system integration."""

    @pytest.mark.asyncio
    async def test_end_to_end_trading_flow(self, test_alpaca_client, test_state_manager):
        """Test end-to-end trading flow."""
        alpaca = test_alpaca_client
        state_manager = test_state_manager

        # Mock a complete trading cycle
        # 1. Get account info
        account = await alpaca.get_account_info()
        assert account

        # 2. Get positions (empty)
        positions = await alpaca.get_positions()
        assert positions == []

        # 3. Submit an order
        order = await alpaca.submit_order("AAPL", 100, "buy", "limit", limit_price=150.0)
        assert order
        assert order["status"] == "accepted"

        # 4. Check order status
        status = await alpaca.get_order_status(order["id"])
        assert status
        assert status["status"] == "filled"

        # 5. Verify state was updated
        state = await state_manager.get_state()
        assert state.daily_trade_count == 1

    @pytest.mark.asyncio
    async def test_risk_management_integration(self):
        """Test risk management integration."""
        risk_manager = RiskManager()

        # Mock portfolio context
        portfolio_context = {
            "total_value": 10000,
            "cash_balance": 5000,
            "positions": [],
            "risk_metrics": {
                "current_drawdown": 0.02,
                "daily_pnl": -300,
                "volatility": 0.08
            }
        }

        # Test trade validation
        validation = await risk_manager.validate_trade_request(
            "AAPL", 50, "buy", 150.0, portfolio_context
        )

        assert validation
        assert "approved" in validation
        assert "risk_score" in validation
        assert validation["risk_score"] >= 0

    @pytest.mark.asyncio
    async def test_event_driven_architecture(self):
        """Test event-driven system components."""
        # Test event publishing
        test_events = []

        async def event_handler(event):
            test_events.append(event)

        # Subscribe to events
        event_manager.subscribe("system_startup", event_handler)
        event_manager.subscribe("trade_executed", event_handler)

        # Publish events
        await event_manager.publish("system_startup", {"test": "data1"})
        await event_manager.publish("trade_executed", {"test": "data2"})

        # Allow async processing
        await asyncio.sleep(0.1)

        assert len(test_events) == 2
        assert test_events[0].event_type == "system_startup"
        assert test_events[1].event_type == "trade_executed"


# Run integration tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
