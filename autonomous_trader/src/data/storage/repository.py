"""Database repository classes for data access layer."""

from datetime import datetime, timedelta
from decimal import Decimal
from typing import List, Optional, Dict, Any, Tuple
from sqlalchemy import select, and_, or_, desc, func, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from .models import (
    Base, MarketData, TradingDecision, Trade, Position,
    PortfolioSnapshot, SmallCapUniverse, SystemConfig, AuditLog, RiskLimit
)
from config.database import db_manager


class MarketDataRepository:
    """Repository for market data operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_latest_price(self, symbol: str) -> Optional[MarketData]:
        """Get the latest price data for a symbol."""
        result = await self.session.execute(
            select(MarketData)
            .where(MarketData.symbol == symbol)
            .order_by(desc(MarketData.timestamp))
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def get_price_history(
        self,
        symbol: str,
        start_date: datetime,
        end_date: datetime,
        limit: int = 1000
    ) -> List[MarketData]:
        """Get historical price data for a symbol."""
        result = await self.session.execute(
            select(MarketData)
            .where(
                and_(
                    MarketData.symbol == symbol,
                    MarketData.timestamp >= start_date,
                    MarketData.timestamp <= end_date
                )
            )
            .order_by(desc(MarketData.timestamp))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def insert_price_data(self, price_data: List[Dict[str, Any]]) -> None:
        """Insert new price data."""
        for data in price_data:
            market_data = MarketData(**data)
            self.session.add(market_data)

        await self.session.commit()

    async def get_symbols_by_market_cap(
        self,
        min_cap: int,
        max_cap: int,
        limit: int = 100
    ) -> List[Tuple[str, Decimal]]:
        """Get symbols filtered by market cap."""
        result = await self.session.execute(
            select(MarketData.symbol, MarketData.market_cap)
            .where(
                and_(
                    MarketData.market_cap >= min_cap,
                    MarketData.market_cap <= max_cap,
                    MarketData.timestamp >= datetime.now() - timedelta(days=1)
                )
            )
            .order_by(desc(MarketData.market_cap))
            .limit(limit)
            .distinct(MarketData.symbol)
        )
        return list(result.tuples().all())


class TradingDecisionRepository:
    """Repository for trading decision operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_decision(self, decision_data: Dict[str, Any]) -> TradingDecision:
        """Create a new trading decision."""
        decision = TradingDecision(**decision_data)
        self.session.add(decision)
        await self.session.commit()
        await self.session.refresh(decision)
        return decision

    async def get_pending_decisions(self) -> List[TradingDecision]:
        """Get all pending trading decisions."""
        result = await self.session.execute(
            select(TradingDecision)
            .where(TradingDecision.executed == False)
            .order_by(desc(TradingDecision.decision_time))
            .options(selectinload(TradingDecision.trades))
        )
        return list(result.scalars().all())

    async def get_decision_by_id(self, decision_id: int) -> Optional[TradingDecision]:
        """Get a trading decision by ID."""
        result = await self.session.execute(
            select(TradingDecision)
            .where(TradingDecision.id == decision_id)
            .options(selectinload(TradingDecision.trades))
        )
        return result.scalar_one_or_none()

    async def update_decision_execution(
        self,
        decision_id: int,
        executed: bool = True,
        execution_time: Optional[datetime] = None
    ) -> None:
        """Update decision execution status."""
        await self.session.execute(
            text("""
                UPDATE trading_decisions
                SET executed = :executed, execution_time = :execution_time
                WHERE id = :decision_id
            """),
            {
                "executed": executed,
                "execution_time": execution_time,
                "decision_id": decision_id
            }
        )
        await self.session.commit()


class TradeRepository:
    """Repository for trade operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_trade(self, trade_data: Dict[str, Any]) -> Trade:
        """Create a new trade record."""
        trade = Trade(**trade_data)
        self.session.add(trade)
        await self.session.commit()
        await self.session.refresh(trade)
        return trade

    async def get_trades_by_symbol(
        self,
        symbol: str,
        limit: int = 100
    ) -> List[Trade]:
        """Get trades for a specific symbol."""
        result = await self.session.execute(
            select(Trade)
            .where(Trade.symbol == symbol)
            .order_by(desc(Trade.execution_time))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def get_recent_trades(
        self,
        hours: int = 24
    ) -> List[Trade]:
        """Get trades from the last N hours."""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        result = await self.session.execute(
            select(Trade)
            .where(Trade.execution_time >= cutoff_time)
            .order_by(desc(Trade.execution_time))
        )
        return list(result.scalars().all())

    async def get_trade_by_order_id(self, alpaca_order_id: str) -> Optional[Trade]:
        """Get trade by Alpaca order ID."""
        result = await self.session.execute(
            select(Trade)
            .where(Trade.alpaca_order_id == alpaca_order_id)
        )
        return result.scalar_one_or_none()


class PositionRepository:
    """Repository for position operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_all_positions(self) -> List[Position]:
        """Get all current positions."""
        result = await self.session.execute(select(Position))
        return list(result.scalars().all())

    async def get_position(self, symbol: str) -> Optional[Position]:
        """Get position for a specific symbol."""
        result = await self.session.execute(
            select(Position)
            .where(Position.symbol == symbol)
        )
        return result.scalar_one_or_none()

    async def update_position(self, symbol: str, **updates) -> Position:
        """Update position data."""
        position = await self.get_position(symbol)
        if not position:
            position = Position(symbol=symbol, quantity=0, average_cost=0)
            self.session.add(position)

        for key, value in updates.items():
            if hasattr(position, key):
                setattr(position, key, value)

        position.last_updated = datetime.now()
        await self.session.commit()
        await self.session.refresh(position)
        return position

    async def get_portfolio_summary(self) -> Dict[str, Any]:
        """Get portfolio summary statistics."""
        result = await self.session.execute(
            text("""
                SELECT
                    COUNT(*) as position_count,
                    SUM(market_value) as total_value,
                    SUM(unrealized_pnl) as total_pnl,
                    AVG(CASE WHEN unrealized_pnl > 0 THEN 1 ELSE 0 END) as win_rate
                FROM positions
            """)
        )
        row = result.first()
        return {
            "position_count": row[0] or 0,
            "total_value": row[1] or 0,
            "total_pnl": row[2] or 0,
            "win_rate": row[3] or 0
        }


class SmallCapRepository:
    """Repository for small-cap universe operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def upsert_stock(self, stock_data: Dict[str, Any]) -> SmallCapUniverse:
        """Insert or update small-cap stock data."""
        symbol = stock_data.pop('symbol')
        stock = await self.get_stock(symbol)

        if stock:
            # Update existing
            for key, value in stock_data.items():
                if hasattr(stock, key):
                    setattr(stock, key, value)
        else:
            # Create new
            stock = SmallCapUniverse(symbol=symbol, **stock_data)
            self.session.add(stock)

        stock.last_screened = datetime.now()
        await self.session.commit()
        await self.session.refresh(stock)
        return stock

    async def get_stock(self, symbol: str) -> Optional[SmallCapUniverse]:
        """Get small-cap stock data."""
        result = await self.session.execute(
            select(SmallCapUniverse)
            .where(SmallCapUniverse.symbol == symbol)
        )
        return result.scalar_one_or_none()

    async def get_tradeable_universe(
        self,
        min_score: float = 0.0,
        limit: int = 100
    ) -> List[SmallCapUniverse]:
        """Get tradeable small-cap stocks by screening score."""
        result = await self.session.execute(
            select(SmallCapUniverse)
            .where(
                and_(
                    SmallCapUniverse.is_tradeable == True,
                    SmallCapUniverse.screening_score >= min_score
                )
            )
            .order_by(desc(SmallCapUniverse.screening_score))
            .limit(limit)
        )
        return list(result.scalars().all())

    async def update_screening_scores(self, scores: Dict[str, float]) -> None:
        """Update screening scores for multiple stocks."""
        for symbol, score in scores.items():
            await self.session.execute(
                text("""
                    UPDATE small_cap_universe
                    SET screening_score = :score, last_screened = NOW()
                    WHERE symbol = :symbol
                """),
                {"score": score, "symbol": symbol}
            )
        await self.session.commit()


class SystemRepository:
    """Repository for system configuration and audit operations."""

    def __init__(self, session: AsyncSession):
        self.session = session

    async def get_config(self, key: str) -> Optional[Dict[str, Any]]:
        """Get system configuration value."""
        result = await self.session.execute(
            select(SystemConfig)
            .where(SystemConfig.key == key)
        )
        config = result.scalar_one_or_none()
        return config.value if config else None

    async def set_config(self, key: str, value: Dict[str, Any], description: str = "") -> None:
        """Set system configuration value."""
        config = SystemConfig(key=key, value=value, description=description)
        self.session.add(config)
        await self.session.commit()

    async def log_audit_event(
        self,
        event_type: str,
        event_description: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        event_data: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log an audit event."""
        audit_log = AuditLog(
            event_type=event_type,
            event_description=event_description,
            user_id=user_id,
            ip_address=ip_address,
            user_agent=user_agent,
            event_data=event_data
        )
        self.session.add(audit_log)
        await self.session.commit()

    async def get_risk_limits(self) -> Dict[str, Decimal]:
        """Get all active risk limits."""
        result = await self.session.execute(
            select(RiskLimit)
            .where(RiskLimit.is_active == True)
        )
        limits = result.scalars().all()
        return {limit.limit_type: limit.limit_value for limit in limits}
