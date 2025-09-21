"""SQLAlchemy models for the autonomous trading system."""

from datetime import datetime
from decimal import Decimal
from typing import Optional, List, Dict, Any
from sqlalchemy import Column, Integer, String, DateTime, Boolean, Numeric, Text, ForeignKey, Index, JSON
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.ext.asyncio import AsyncAttrs


class Base(AsyncAttrs, DeclarativeBase):
    """Base class for all models."""
    pass


class MarketData(Base):
    """Market data model with TimescaleDB hypertable support."""

    __tablename__ = "market_data"
    __table_args__ = (
        Index('idx_market_data_symbol_timestamp', 'symbol', 'timestamp'),
        Index('idx_market_data_timestamp', 'timestamp'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    open_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 6), nullable=True)
    high_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 6), nullable=True)
    low_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 6), nullable=True)
    close_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 6), nullable=True)
    volume: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    market_cap: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)


class TradingDecision(Base):
    """Trading decision model for AI reasoning and execution tracking."""

    __tablename__ = "trading_decisions"
    __table_args__ = (
        Index('idx_trading_decisions_symbol', 'symbol'),
        Index('idx_trading_decisions_decision_time', 'decision_time'),
        Index('idx_trading_decisions_executed', 'executed'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    decision_type: Mapped[str] = mapped_column(String(20), nullable=False)  # BUY, SELL, HOLD
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 3), nullable=True)
    ai_reasoning: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    market_analysis: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    risk_assessment: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    decision_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    executed: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    execution_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    outcome_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)

    # Relationships
    trades: Mapped[List["Trade"]] = relationship("Trade", back_populates="decision")


class Trade(Base):
    """Trade execution model."""

    __tablename__ = "trades"
    __table_args__ = (
        Index('idx_trades_symbol', 'symbol'),
        Index('idx_trades_execution_time', 'execution_time'),
        Index('idx_trades_alpaca_order_id', 'alpaca_order_id'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    alpaca_order_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, index=True)
    side: Mapped[str] = mapped_column(String(4), nullable=False)  # BUY, SELL
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    execution_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    trade_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    fees: Mapped[Decimal] = mapped_column(Numeric(8, 2), default=Decimal('0'))
    strategy_id: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    decision_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey('trading_decisions.id'), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)

    # Relationships
    decision: Mapped[Optional[TradingDecision]] = relationship("TradingDecision", back_populates="trades")


class Position(Base):
    """Portfolio position model."""

    __tablename__ = "positions"
    __table_args__ = (
        Index('idx_positions_symbol', 'symbol', unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    symbol: Mapped[str] = mapped_column(String(10), nullable=False, unique=True, index=True)
    quantity: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    average_cost: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    current_price: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 6), nullable=True)
    market_value: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    unrealized_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    last_updated: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)


class PortfolioSnapshot(Base):
    """Portfolio performance snapshot model."""

    __tablename__ = "portfolio_snapshots"
    __table_args__ = (
        Index('idx_portfolio_snapshots_date', 'snapshot_date', unique=True),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    snapshot_date: Mapped[datetime.date] = mapped_column(DateTime(timezone=False), nullable=False, unique=True, index=True)
    total_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    cash_balance: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    positions_value: Mapped[Decimal] = mapped_column(Numeric(15, 2), nullable=False)
    daily_pnl: Mapped[Optional[Decimal]] = mapped_column(Numeric(15, 2), nullable=True)
    total_return: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    max_drawdown: Mapped[Optional[Decimal]] = mapped_column(Numeric(8, 4), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)


class SmallCapUniverse(Base):
    """Small-cap stock screening results model."""

    __tablename__ = "small_cap_universe"
    __table_args__ = (
        Index('idx_small_cap_universe_market_cap', 'market_cap'),
        Index('idx_small_cap_universe_screening_score', 'screening_score'),
        Index('idx_small_cap_universe_last_screened', 'last_screened'),
    )

    symbol: Mapped[str] = mapped_column(String(10), primary_key=True)
    company_name: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    market_cap: Mapped[Optional[Decimal]] = mapped_column(Numeric(20, 2), nullable=True)
    daily_volume: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    sector: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    screening_score: Mapped[Optional[Decimal]] = mapped_column(Numeric(5, 3), nullable=True)
    is_tradeable: Mapped[bool] = mapped_column(Boolean, default=True)
    last_screened: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)
    fundamentals: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    technicals: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)


class SystemConfig(Base):
    """System configuration model."""

    __tablename__ = "system_config"

    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)


class AuditLog(Base):
    """Audit log model for system activities."""

    __tablename__ = "audit_log"
    __table_args__ = (
        Index('idx_audit_log_event_type', 'event_type'),
        Index('idx_audit_log_created_at', 'created_at'),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    event_type: Mapped[str] = mapped_column(String(50), nullable=False, index=True)
    event_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    user_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    ip_address: Mapped[Optional[str]] = mapped_column(String(50), nullable=True)
    user_agent: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    event_data: Mapped[Optional[Dict[str, Any]]] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now, index=True)


class RiskLimit(Base):
    """Risk management limits model."""

    __tablename__ = "risk_limits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    limit_type: Mapped[str] = mapped_column(String(50), nullable=False, unique=True)
    limit_value: Mapped[Decimal] = mapped_column(Numeric(15, 6), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=datetime.now)
