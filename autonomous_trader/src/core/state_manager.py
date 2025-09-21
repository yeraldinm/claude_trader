"""State management for the autonomous trading system."""

import asyncio
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field, asdict
import pickle
import hashlib

from config.settings import settings
from .events import event_manager, EventType

logger = logging.getLogger(__name__)


@dataclass
class SystemState:
    """System state data structure."""

    # System status
    is_running: bool = False
    emergency_stop: bool = False
    last_startup_time: Optional[datetime] = None
    last_shutdown_time: Optional[datetime] = None

    # Trading status
    trading_enabled: bool = True
    last_trade_time: Optional[datetime] = None
    daily_trade_count: int = 0
    daily_pnl: float = 0.0

    # Portfolio state
    portfolio_value: float = 0.0
    cash_balance: float = 0.0
    positions_count: int = 0
    last_portfolio_update: Optional[datetime] = None

    # Risk metrics
    current_drawdown: float = 0.0
    max_drawdown_today: float = 0.0
    risk_limit_breaches: int = 0
    consecutive_losses: int = 0

    # AI state
    last_ai_analysis: Optional[datetime] = None
    ai_decision_count: int = 0
    ai_success_rate: float = 0.0

    # Market data
    market_data_age: Optional[datetime] = None
    last_screening_run: Optional[datetime] = None
    screening_candidates: List[str] = field(default_factory=list)

    # Performance tracking
    session_start_time: Optional[datetime] = None
    total_runtime_hours: float = 0.0
    error_count: int = 0
    warning_count: int = 0

    def to_dict(self) -> Dict[str, Any]:
        """Convert state to dictionary."""
        data = asdict(self)
        # Convert datetime objects to ISO strings
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
        return data

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'SystemState':
        """Create state from dictionary."""
        # Convert ISO strings back to datetime objects
        for key, value in data.items():
            if isinstance(value, str) and key.endswith('_time'):
                try:
                    data[key] = datetime.fromisoformat(value)
                except (ValueError, TypeError):
                    data[key] = None

        return cls(**data)

    def get_uptime(self) -> timedelta:
        """Get system uptime."""
        if self.session_start_time:
            return datetime.now() - self.session_start_time
        return timedelta()

    def is_market_hours(self) -> bool:
        """Check if currently in market hours."""
        now = datetime.now()
        market_open = time(9, 30)  # 9:30 AM ET
        market_close = time(16, 0)  # 4:00 PM ET

        current_time = now.time()
        return market_open <= current_time <= market_close

    def should_trigger_emergency_stop(self) -> bool:
        """Check if emergency stop conditions are met."""
        return (
            self.emergency_stop or
            self.current_drawdown >= settings.max_drawdown or
            self.daily_pnl <= -settings.max_daily_loss * 100 or
            self.risk_limit_breaches >= 3
        )


class StateManager:
    """Manages system state persistence and recovery."""

    def __init__(self):
        self.state = SystemState()
        self._state_file = "data/system_state.pkl"
        self._backup_interval = timedelta(hours=1)
        self._last_backup = datetime.min
        self._lock = asyncio.Lock()

    async def initialize(self):
        """Initialize state manager and load saved state."""
        await self._load_state()
        await event_manager.publish(
            EventType.SYSTEM_STARTUP,
            data={"message": "State manager initialized"},
            source="state_manager"
        )

    async def _load_state(self):
        """Load state from file."""
        try:
            import os
            if os.path.exists(self._state_file):
                with open(self._state_file, 'rb') as f:
                    data = pickle.load(f)
                    self.state = SystemState.from_dict(data)
                    logger.info("System state loaded from file")
            else:
                logger.info("No existing state file found, starting fresh")
        except Exception as e:
            logger.error(f"Failed to load system state: {e}")
            self.state = SystemState()

    async def _save_state(self):
        """Save state to file."""
        async with self._lock:
            try:
                import os
                os.makedirs(os.path.dirname(self._state_file), exist_ok=True)
                with open(self._state_file, 'wb') as f:
                    pickle.dump(self.state.to_dict(), f)
                    logger.debug("System state saved to file")
            except Exception as e:
                logger.error(f"Failed to save system state: {e}")

    async def _periodic_backup(self):
        """Periodic state backup."""
        while True:
            try:
                await asyncio.sleep(self._backup_interval.total_seconds())
                if datetime.now() - self._last_backup >= self._backup_interval:
                    await self._save_state()
                    self._last_backup = datetime.now()
            except Exception as e:
                logger.error(f"Periodic backup failed: {e}")

    async def start(self):
        """Start the state manager."""
        # Start periodic backup
        asyncio.create_task(self._periodic_backup())

        # Load initial state
        await self.initialize()

        # Set session start time if not set
        if not self.state.session_start_time:
            self.state.session_start_time = datetime.now()
            # Don't save state here to avoid potential lock conflicts during startup

        logger.info("State manager started")

    async def stop(self):
        """Stop the state manager."""
        await self._save_state()
        logger.info("State manager stopped")

    async def get_state(self) -> SystemState:
        """Get current system state."""
        return self.state

    async def update_state(self, **updates):
        """Update system state."""
        async with self._lock:
            updated = False
            for key, value in updates.items():
                if hasattr(self.state, key):
                    setattr(self.state, key, value)
                    updated = True

            if updated:
                await self._save_state()

    async def record_trade(self, trade_data: Dict[str, Any]):
        """Record a trade execution."""
        self.state.last_trade_time = datetime.now()
        self.state.daily_trade_count += 1

        if 'pnl' in trade_data:
            self.state.daily_pnl += trade_data['pnl']

            if trade_data['pnl'] < 0:
                self.state.consecutive_losses += 1
            else:
                self.state.consecutive_losses = 0

        await self.update_state(
            last_trade_time=self.state.last_trade_time,
            daily_trade_count=self.state.daily_trade_count,
            daily_pnl=self.state.daily_pnl,
            consecutive_losses=self.state.consecutive_losses
        )

    async def record_ai_decision(self, decision_data: Dict[str, Any]):
        """Record an AI decision."""
        self.state.last_ai_analysis = datetime.now()
        self.state.ai_decision_count += 1

        if 'success' in decision_data:
            # Simple success rate calculation
            total_decisions = self.state.ai_decision_count
            successful_decisions = getattr(self.state, 'successful_ai_decisions', 0)
            if decision_data['success']:
                successful_decisions += 1
            self.state.ai_success_rate = successful_decisions / total_decisions

        await self.update_state(
            last_ai_analysis=self.state.last_ai_analysis,
            ai_decision_count=self.state.ai_decision_count,
            ai_success_rate=self.state.ai_success_rate
        )

    async def update_portfolio_metrics(self, metrics: Dict[str, Any]):
        """Update portfolio metrics."""
        self.state.portfolio_value = metrics.get('total_value', self.state.portfolio_value)
        self.state.cash_balance = metrics.get('cash_balance', self.state.cash_balance)
        self.state.positions_count = metrics.get('positions_count', self.state.positions_count)
        self.state.current_drawdown = metrics.get('current_drawdown', self.state.current_drawdown)
        self.state.last_portfolio_update = datetime.now()

        # Update max drawdown today
        if self.state.current_drawdown > self.state.max_drawdown_today:
            self.state.max_drawdown_today = self.state.current_drawdown

        await self.update_state(
            portfolio_value=self.state.portfolio_value,
            cash_balance=self.state.cash_balance,
            positions_count=self.state.positions_count,
            current_drawdown=self.state.current_drawdown,
            max_drawdown_today=self.state.max_drawdown_today,
            last_portfolio_update=self.state.last_portfolio_update
        )

    async def set_emergency_stop(self, enabled: bool = True, reason: str = ""):
        """Set emergency stop state."""
        self.state.emergency_stop = enabled

        await self.update_state(emergency_stop=self.state.emergency_stop)

        await event_manager.publish(
            EventType.EMERGENCY_STOP,
            data={
                "enabled": enabled,
                "reason": reason,
                "timestamp": datetime.now().isoformat()
            },
            source="state_manager"
        )

        if enabled:
            logger.warning(f"Emergency stop activated: {reason}")
        else:
            logger.info("Emergency stop deactivated")

    async def record_error(self, error: str):
        """Record a system error."""
        self.state.error_count += 1
        await self.update_state(error_count=self.state.error_count)

        await event_manager.publish(
            EventType.ERROR_OCCURRED,
            data={
                "error": error,
                "timestamp": datetime.now().isoformat()
            },
            source="state_manager"
        )

    async def record_warning(self, warning: str):
        """Record a system warning."""
        self.state.warning_count += 1
        await self.update_state(warning_count=self.state.warning_count)

    def get_system_health(self) -> Dict[str, Any]:
        """Get system health metrics."""
        uptime = self.state.get_uptime()
        is_healthy = (
            self.state.is_running and
            not self.state.emergency_stop and
            self.state.error_count < 10 and
            uptime.total_seconds() > 0
        )

        return {
            "healthy": is_healthy,
            "uptime_seconds": uptime.total_seconds(),
            "emergency_stop": self.state.emergency_stop,
            "trading_enabled": self.state.trading_enabled,
            "current_drawdown": self.state.current_drawdown,
            "daily_pnl": self.state.daily_pnl,
            "error_count": self.state.error_count,
            "warning_count": self.state.warning_count,
            "portfolio_value": self.state.portfolio_value,
            "positions_count": self.state.positions_count,
            "ai_success_rate": self.state.ai_success_rate
        }

    def get_state_summary(self) -> Dict[str, Any]:
        """Get a summary of the current state."""
        return {
            "is_running": self.state.is_running,
            "emergency_stop": self.state.emergency_stop,
            "trading_enabled": self.state.trading_enabled,
            "portfolio_value": self.state.portfolio_value,
            "cash_balance": self.state.cash_balance,
            "positions_count": self.state.positions_count,
            "current_drawdown": self.state.current_drawdown,
            "daily_pnl": self.state.daily_pnl,
            "daily_trades": self.state.daily_trade_count,
            "consecutive_losses": self.state.consecutive_losses,
            "ai_decisions": self.state.ai_decision_count,
            "ai_success_rate": self.state.ai_success_rate,
            "last_trade": self.state.last_trade_time,
            "last_ai_analysis": self.state.last_ai_analysis,
            "market_hours": self.state.is_market_hours()
        }


# Global state manager instance
state_manager = StateManager()
