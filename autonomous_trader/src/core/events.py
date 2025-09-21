"""Event-driven architecture for the autonomous trading system."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Callable, Optional, Union
from dataclasses import dataclass, field
from enum import Enum
import json

logger = logging.getLogger(__name__)


class EventType(Enum):
    """Event types in the trading system."""

    # Market events
    MARKET_OPEN = "market_open"
    MARKET_CLOSE = "market_close"
    PRICE_UPDATE = "price_update"
    VOLUME_SPIKE = "volume_spike"

    # Trading events
    TRADE_EXECUTED = "trade_executed"
    ORDER_SUBMITTED = "order_submitted"
    ORDER_FILLED = "order_filled"
    ORDER_REJECTED = "order_rejected"

    # AI decision events
    AI_DECISION_MADE = "ai_decision_made"
    SCREENING_COMPLETED = "screening_completed"
    PORTFOLIO_REBALANCED = "portfolio_rebalanced"

    # Risk events
    RISK_LIMIT_BREACHED = "risk_limit_breached"
    DRAWDOWN_WARNING = "drawdown_warning"
    EMERGENCY_STOP = "emergency_stop"

    # System events
    SYSTEM_STARTUP = "system_startup"
    SYSTEM_SHUTDOWN = "system_shutdown"
    DATABASE_BACKUP = "database_backup"
    ERROR_OCCURRED = "error_occurred"


@dataclass
class Event:
    """Event data structure."""

    event_type: EventType
    timestamp: datetime = field(default_factory=datetime.now)
    data: Dict[str, Any] = field(default_factory=dict)
    source: str = ""
    correlation_id: Optional[str] = None
    priority: int = 1  # 1-5, where 5 is highest priority

    def to_dict(self) -> Dict[str, Any]:
        """Convert event to dictionary."""
        return {
            "event_type": self.event_type.value,
            "timestamp": self.timestamp.isoformat(),
            "data": self.data,
            "source": self.source,
            "correlation_id": self.correlation_id,
            "priority": self.priority
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Event':
        """Create event from dictionary."""
        return cls(
            event_type=EventType(data["event_type"]),
            timestamp=datetime.fromisoformat(data["timestamp"]),
            data=data["data"],
            source=data["source"],
            correlation_id=data.get("correlation_id"),
            priority=data.get("priority", 1)
        )


class EventBus:
    """Event bus for publish-subscribe pattern."""

    def __init__(self):
        self._subscribers: Dict[EventType, List[Callable]] = {}
        self._event_history: List[Event] = []
        self._max_history = 10000
        self._lock = asyncio.Lock()

    def subscribe(self, event_type: EventType, handler: Callable) -> None:
        """Subscribe to an event type."""
        if event_type not in self._subscribers:
            self._subscribers[event_type] = []
        self._subscribers[event_type].append(handler)
        logger.info(f"Subscribed handler {handler.__name__} to {event_type.value}")

    def unsubscribe(self, event_type: EventType, handler: Callable) -> None:
        """Unsubscribe from an event type."""
        if event_type in self._subscribers:
            self._subscribers[event_type].remove(handler)
            logger.info(f"Unsubscribed handler {handler.__name__} from {event_type.value}")

    async def publish(self, event: Event) -> None:
        """Publish an event to all subscribers."""
        async with self._lock:
            # Store event in history
            self._event_history.append(event)
            if len(self._event_history) > self._max_history:
                self._event_history.pop(0)

            # Notify subscribers
            if event.event_type in self._subscribers:
                tasks = []
                for handler in self._subscribers[event.event_type]:
                    task = asyncio.create_task(self._safe_call_handler(handler, event))
                    tasks.append(task)

                if tasks:
                    await asyncio.gather(*tasks, return_exceptions=True)

            logger.debug(f"Published event: {event.event_type.value}")

    async def _safe_call_handler(self, handler: Callable, event: Event) -> None:
        """Safely call an event handler."""
        try:
            if asyncio.iscoroutinefunction(handler):
                await handler(event)
            else:
                handler(event)
        except Exception as e:
            logger.error(f"Error in event handler {handler.__name__}: {e}")

    def get_event_history(
        self,
        event_type: Optional[EventType] = None,
        limit: int = 100
    ) -> List[Event]:
        """Get event history."""
        history = self._event_history

        if event_type:
            history = [e for e in history if e.event_type == event_type]

        return history[-limit:] if limit > 0 else history

    def clear_history(self) -> None:
        """Clear event history."""
        self._event_history.clear()


class EventManager:
    """High-level event manager with additional functionality."""

    def __init__(self):
        self.bus = EventBus()
        self._event_handlers = {}
        self._is_running = False
        self._background_tasks = set()

    def subscribe(self, event_type: EventType, handler: Callable) -> None:
        """Subscribe to an event type."""
        self.bus.subscribe(event_type, handler)

    def unsubscribe(self, event_type: EventType, handler: Callable) -> None:
        """Unsubscribe from an event type."""
        self.bus.unsubscribe(event_type, handler)

    async def publish(
        self,
        event_type: EventType,
        data: Dict[str, Any] = None,
        source: str = "",
        correlation_id: Optional[str] = None,
        priority: int = 1
    ) -> None:
        """Publish an event."""
        if data is None:
            data = {}

        event = Event(
            event_type=event_type,
            data=data,
            source=source,
            correlation_id=correlation_id,
            priority=priority
        )

        await self.bus.publish(event)

    async def start(self) -> None:
        """Start the event manager."""
        self._is_running = True
        logger.info("Event manager started")

    async def stop(self) -> None:
        """Stop the event manager."""
        self._is_running = False

        # Cancel background tasks
        for task in self._background_tasks:
            if not task.done():
                task.cancel()

        await asyncio.gather(*self._background_tasks, return_exceptions=True)
        self._background_tasks.clear()

        logger.info("Event manager stopped")

    def create_correlation_id(self) -> str:
        """Create a correlation ID for event tracking."""
        import uuid
        return str(uuid.uuid4())

    async def publish_with_correlation(
        self,
        event_type: EventType,
        data: Dict[str, Any] = None,
        source: str = ""
    ) -> str:
        """Publish an event with correlation tracking."""
        correlation_id = self.create_correlation_id()
        await self.publish(
            event_type=event_type,
            data=data or {},
            source=source,
            correlation_id=correlation_id
        )
        return correlation_id


# Global event manager instance
event_manager = EventManager()
