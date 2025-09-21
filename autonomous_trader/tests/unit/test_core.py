"""Unit tests for core system components."""

import pytest
import asyncio
from datetime import datetime
from unittest.mock import Mock, AsyncMock, patch

from src.core.events import EventType, Event, EventManager, event_manager
from src.core.state_manager import SystemState, StateManager, state_manager
from src.core.scheduler import TradingScheduler, trading_scheduler


class TestEventSystem:
    """Test the event system."""

    def test_event_creation(self):
        """Test event creation."""
        event = Event(
            event_type=EventType.SYSTEM_STARTUP,
            data={"message": "test"},
            source="test"
        )

        assert event.event_type == EventType.SYSTEM_STARTUP
        assert event.data == {"message": "test"}
        assert event.source == "test"
        assert event.priority == 1

    def test_event_to_dict(self):
        """Test event serialization."""
        event = Event(
            event_type=EventType.TRADE_EXECUTED,
            data={"symbol": "AAPL"},
            source="trading"
        )

        event_dict = event.to_dict()
        assert event_dict["event_type"] == "trade_executed"
        assert event_dict["data"]["symbol"] == "AAPL"
        assert "timestamp" in event_dict

    def test_event_from_dict(self):
        """Test event deserialization."""
        data = {
            "event_type": "system_startup",
            "timestamp": "2024-01-01T12:00:00",
            "data": {"message": "test"},
            "source": "test"
        }

        event = Event.from_dict(data)
        assert event.event_type == EventType.SYSTEM_STARTUP
        assert event.data == {"message": "test"}

    @pytest.mark.asyncio
    async def test_event_manager_publish_subscribe(self):
        """Test event publishing and subscribing."""

        # Create test handler
        received_events = []

        async def test_handler(event):
            received_events.append(event)

        # Subscribe to event
        event_manager.subscribe(EventType.SYSTEM_STARTUP, test_handler)

        # Publish event
        await event_manager.publish(
            EventType.SYSTEM_STARTUP,
            data={"test": "data"},
            source="test"
        )

        # Check if event was received
        await asyncio.sleep(0.1)  # Allow async processing
        assert len(received_events) == 1
        assert received_events[0].event_type == EventType.SYSTEM_STARTUP
        assert received_events[0].data == {"test": "data"}

        # Clean up
        event_manager.unsubscribe(EventType.SYSTEM_STARTUP, test_handler)


class TestStateManager:
    """Test the state manager."""

    @pytest.mark.asyncio
    async def test_state_initialization(self):
        """Test state manager initialization."""
        manager = StateManager()

        # Initial state should be default
        state = await manager.get_state()
        assert state.is_running == False
        assert state.emergency_stop == False
        assert state.portfolio_value == 0.0

    @pytest.mark.asyncio
    async def test_state_updates(self):
        """Test state updates."""
        manager = StateManager()

        # Update state
        await manager.update_state(
            portfolio_value=10000.0,
            trading_enabled=True,
            is_running=True
        )

        # Check updated state
        state = await manager.get_state()
        assert state.portfolio_value == 10000.0
        assert state.trading_enabled == True
        assert state.is_running == True

    @pytest.mark.asyncio
    async def test_emergency_stop(self):
        """Test emergency stop functionality."""
        manager = StateManager()

        # Trigger emergency stop
        await manager.set_emergency_stop(True, "Test emergency")

        # Check state
        state = await manager.get_state()
        assert state.emergency_stop == True

        # Resume trading
        await manager.set_emergency_stop(False, "Test resume")
        state = await manager.get_state()
        assert state.emergency_stop == False

    @pytest.mark.asyncio
    async def test_record_trade(self):
        """Test trade recording."""
        manager = StateManager()

        # Record a trade
        await manager.record_trade({
            "symbol": "AAPL",
            "side": "buy",
            "quantity": 100,
            "price": 150.0,
            "pnl": 500.0
        })

        # Check state
        state = await manager.get_state()
        assert state.daily_trade_count == 1
        assert state.daily_pnl == 500.0

    @pytest.mark.asyncio
    async def test_record_ai_decision(self):
        """Test AI decision recording."""
        manager = StateManager()

        # Record AI decision
        await manager.record_ai_decision({
            "symbol": "AAPL",
            "decision_type": "BUY",
            "confidence": 80,
            "success": True
        })

        # Check state
        state = await manager.get_state()
        assert state.ai_decision_count == 1
        assert state.ai_success_rate == 1.0

    @pytest.mark.asyncio
    async def test_system_health(self):
        """Test system health monitoring."""
        manager = StateManager()

        # Get initial health
        health = manager.get_system_health()
        assert "healthy" in health
        assert "uptime_seconds" in health
        assert "error_count" in health

    @pytest.mark.asyncio
    async def test_state_summary(self):
        """Test state summary generation."""
        manager = StateManager()

        # Update some state
        await manager.update_state(
            portfolio_value=10000.0,
            positions_count=5,
            trading_enabled=True
        )

        # Get summary
        summary = manager.get_state_summary()
        assert "portfolio_value" in summary
        assert "positions_count" in summary
        assert "trading_enabled" in summary


class TestTradingScheduler:
    """Test the trading scheduler."""

    def test_scheduler_creation(self):
        """Test scheduler creation."""
        scheduler = TradingScheduler()

        assert scheduler._is_running == False
        assert len(scheduler._jobs) == 0

    def test_job_management(self):
        """Test job management functions."""
        scheduler = TradingScheduler()

        # Create a mock job
        mock_job = Mock()
        mock_job.id = "test_job"
        mock_job.name = "Test Job"
        mock_job.enabled = True

        # Add job
        scheduler.add_job(mock_job)
        assert "test_job" in scheduler._jobs

        # Enable/disable job
        assert scheduler.enable_job("test_job") == True
        assert scheduler.disable_job("test_job") == True

        # Remove job
        assert scheduler.remove_job("test_job") == True
        assert "test_job" not in scheduler._jobs

    def test_market_hours_check(self):
        """Test market hours detection."""
        scheduler = TradingScheduler()

        # Mock the state manager
        state = Mock()
        state.is_market_hours.return_value = True
        scheduler._get_market_timezone = Mock(return_value=Mock())

        # Test would need actual implementation of market hours logic
        # This is a placeholder for the actual test
        assert hasattr(scheduler, '_get_market_timezone')


class TestSystemIntegration:
    """Test system integration."""

    @pytest.mark.asyncio
    async def test_system_startup_sequence(self):
        """Test the system startup sequence."""
        # This would test the actual startup sequence
        # For now, just verify the components exist
        assert hasattr(event_manager, 'start')
        assert hasattr(state_manager, 'start')
        assert hasattr(trading_scheduler, 'start')

    @pytest.mark.asyncio
    async def test_error_handling(self):
        """Test error handling in the system."""
        manager = StateManager()

        # Record an error
        await manager.record_error("Test error")

        # Check error count
        state = await manager.get_state()
        assert state.error_count == 1

        # Record a warning
        await manager.record_warning("Test warning")
        state = await manager.get_state()
        assert state.warning_count == 1

    @pytest.mark.asyncio
    async def test_correlation_id_generation(self):
        """Test correlation ID generation."""
        manager = EventManager()

        # Generate correlation ID
        correlation_id = manager.create_correlation_id()

        assert correlation_id
        assert len(correlation_id) == 36  # UUID length

    @pytest.mark.asyncio
    async def test_event_history(self):
        """Test event history tracking."""
        manager = EventManager()

        # Publish some events
        await manager.publish(EventType.SYSTEM_STARTUP, data={"test": "data1"})
        await manager.publish(EventType.TRADE_EXECUTED, data={"test": "data2"})

        # Check history
        history = manager.bus.get_event_history(limit=10)
        assert len(history) >= 2

        # Check history filtering
        startup_events = manager.bus.get_event_history(EventType.SYSTEM_STARTUP)
        assert len(startup_events) >= 1


# Run tests
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
