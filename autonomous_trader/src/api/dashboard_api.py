"""Dashboard API for GUI interface."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from fastapi import APIRouter, HTTPException, Query, Depends
import plotly.graph_objects as go
import plotly.express as px
import pandas as pd

import sys
from pathlib import Path

# Add parent directories to Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.settings import settings
from src.core.state_manager import state_manager
from src.trading.portfolio_manager import portfolio_manager
from src.trading.alpaca_client import alpaca_client
from src.data.small_cap_screener import small_cap_screener
from src.api.middleware.security import security_manager

logger = logging.getLogger(__name__)

router = APIRouter()


@router.get("/portfolio")
async def get_portfolio_data():
    """Get portfolio data for dashboard."""

    try:
        portfolio_context = await portfolio_manager.get_portfolio_context()

        if not portfolio_context:
            return {
                "error": "Cannot retrieve portfolio data",
                "timestamp": datetime.now().isoformat()
            }

        # Format positions for display
        positions = portfolio_context.get('positions', [])
        formatted_positions = []

        for pos in positions:
            formatted_positions.append({
                "symbol": pos['symbol'],
                "quantity": float(pos['qty']),
                "avg_cost": float(pos['avg_entry_price']),
                "current_price": float(pos['current_price']),
                "market_value": float(pos['market_value']),
                "unrealized_pnl": float(pos['unrealized_pnl'] or 0),
                "pnl_percent": float(pos['unrealized_pnl_percent'] or 0),
                "weight": float(pos.get('weight', 0))
            })

        return {
            "summary": portfolio_context.get('summary', {}),
            "positions": formatted_positions,
            "account": portfolio_context.get('account', {}),
            "risk_metrics": portfolio_context.get('risk_metrics', {}),
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting portfolio data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/performance")
async def get_performance_data(days: int = Query(30, ge=1, le=365)):
    """Get performance data for charts."""

    try:
        # Get portfolio performance
        performance = await portfolio_manager.get_portfolio_performance(days=days)

        # Get positions for allocation chart
        portfolio_context = await portfolio_manager.get_portfolio_context()
        positions = portfolio_context.get('positions', [])

        # Create allocation data
        allocation_data = []
        for pos in positions:
            allocation_data.append({
                "symbol": pos['symbol'],
                "value": float(pos['market_value']),
                "weight": float(pos.get('weight', 0)),
                "pnl": float(pos['unrealized_pnl'] or 0)
            })

        # Get recent trades
        recent_trades = await alpaca_client.get_order_history(limit=20)

        return {
            "performance": performance,
            "allocation": allocation_data,
            "recent_trades": recent_trades,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting performance data: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/ai-decisions")
async def get_ai_decisions(limit: int = Query(20, ge=1, le=100)):
    """Get recent AI trading decisions."""

    try:
        # This would get from database in real implementation
        # For now, return sample data
        sample_decisions = [
            {
                "symbol": "PLTR",
                "decision_type": "BUY",
                "confidence": 78,
                "position_size": 8,
                "entry_price": 25.50,
                "target_price": 28.00,
                "stop_loss": 23.00,
                "rationale": "Strong fundamentals with technical breakout",
                "timestamp": datetime.now().isoformat()
            },
            {
                "symbol": "SOFI",
                "decision_type": "HOLD",
                "confidence": 65,
                "position_size": 0,
                "entry_price": 8.20,
                "target_price": 10.00,
                "stop_loss": 7.50,
                "rationale": "Waiting for earnings catalyst",
                "timestamp": (datetime.now() - timedelta(hours=2)).isoformat()
            }
        ]

        return {
            "decisions": sample_decisions[:limit],
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting AI decisions: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/screening-results")
async def get_screening_results(limit: int = Query(20, ge=1, le=100)):
    """Get small-cap screening results."""

    try:
        # Get top candidates from screener
        candidates = await small_cap_screener.get_top_candidates(limit=limit)

        formatted_candidates = []
        for candidate in candidates:
            formatted_candidates.append({
                "symbol": candidate.symbol,
                "company_name": candidate.company_name,
                "market_cap": float(candidate.market_cap) if candidate.market_cap else 0,
                "daily_volume": candidate.daily_volume or 0,
                "sector": candidate.sector,
                "screening_score": float(candidate.screening_score) if candidate.screening_score else 0,
                "is_tradeable": candidate.is_tradeable,
                "last_screened": candidate.last_screened.isoformat() if candidate.last_screened else None,
                "fundamentals": candidate.fundamentals or {},
                "technicals": candidate.technicals or {}
            })

        return {
            "candidates": formatted_candidates,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting screening results: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/system-status")
async def get_system_status():
    """Get comprehensive system status."""

    try:
        system_state = await state_manager.get_state()
        system_health = state_manager.get_system_health()
        portfolio_context = await portfolio_manager.get_portfolio_context()

        return {
            "system": {
                "status": "healthy" if system_health["healthy"] else "degraded",
                "uptime": str(system_state.get_uptime()),
                "trading_enabled": system_state.trading_enabled,
                "emergency_stop": system_state.emergency_stop,
                "last_ai_analysis": system_state.last_ai_analysis.isoformat() if system_state.last_ai_analysis else None
            },
            "portfolio": {
                "total_value": portfolio_context.get('total_value', system_state.portfolio_value),
                "positions_count": portfolio_context.get('position_count', system_state.positions_count),
                "daily_pnl": portfolio_context.get('risk_metrics', {}).get('daily_pnl', system_state.daily_pnl),
                "current_drawdown": portfolio_context.get('risk_metrics', {}).get('current_drawdown', system_state.current_drawdown)
            },
            "ai": {
                "decisions_today": system_state.ai_decision_count,
                "success_rate": system_state.ai_success_rate,
                "last_analysis": system_state.last_ai_analysis.isoformat() if system_state.last_ai_analysis else None
            },
            "risk": {
                "breaches": system_state.risk_limit_breaches,
                "error_count": system_state.error_count,
                "warning_count": system_state.warning_count
            },
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting system status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/charts/portfolio-performance")
async def get_portfolio_performance_chart(days: int = Query(30, ge=1, le=365)):
    """Get portfolio performance chart data."""

    try:
        # Create sample performance data
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        dates = pd.date_range(start=start_date, end=end_date, freq='D')

        # Sample portfolio values (would come from actual data)
        base_value = 10000
        portfolio_values = []
        current_value = base_value

        for i, date in enumerate(dates):
            # Simulate some growth with volatility
            daily_return = 0.001 + 0.002 * (0.5 - (i % 10) / 10)  # Small positive bias
            current_value *= (1 + daily_return)
            portfolio_values.append(current_value)

        # Create Plotly figure
        fig = go.Figure()
        fig.add_trace(go.Scatter(
            x=dates,
            y=portfolio_values,
            mode='lines',
            name='Portfolio Value',
            line=dict(color='blue', width=2)
        ))

        fig.update_layout(
            title="Portfolio Performance",
            xaxis_title="Date",
            yaxis_title="Portfolio Value ($)",
            height=400
        )

        return {
            "chart": fig.to_json(),
            "data": {
                "dates": dates.strftime('%Y-%m-%d').tolist(),
                "values": portfolio_values
            },
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error creating portfolio performance chart: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/charts/position-allocation")
async def get_position_allocation_chart():
    """Get position allocation chart data."""

    try:
        portfolio_context = await portfolio_manager.get_portfolio_context()
        positions = portfolio_context.get('positions', [])

        if not positions:
            return {
                "chart": "{}",
                "data": [],
                "message": "No positions to display"
            }

        # Prepare data
        symbols = [pos['symbol'] for pos in positions]
        values = [float(pos['market_value']) for pos in positions]

        # Create pie chart
        fig = go.Figure(data=[go.Pie(
            labels=symbols,
            values=values,
            hole=0.3
        )])

        fig.update_layout(
            title="Portfolio Allocation",
            height=400
        )

        return {
            "chart": fig.to_json(),
            "data": {
                "symbols": symbols,
                "values": values
            },
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error creating position allocation chart: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/emergency-stop")
async def trigger_emergency_stop(reason: str = "Manual emergency stop"):
    """Trigger emergency stop."""

    try:
        await state_manager.set_emergency_stop(True, reason)

        # Cancel all pending orders
        await alpaca_client._cancel_all_orders()

        return {
            "success": True,
            "message": f"Emergency stop activated: {reason}",
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error triggering emergency stop: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/resume-trading")
async def resume_trading():
    """Resume trading after emergency stop."""

    try:
        await state_manager.set_emergency_stop(False, "Trading resumed")

        return {
            "success": True,
            "message": "Trading resumed",
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error resuming trading: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/risk-report")
async def get_risk_report():
    """Get comprehensive risk report."""

    try:
        from trading.risk_manager import risk_manager

        risk_report = await risk_manager.get_risk_report()

        return {
            "risk_report": risk_report,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting risk report: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.get("/logs")
async def get_recent_logs(limit: int = Query(50, ge=1, le=500)):
    """Get recent system logs."""

    try:
        # This would read from actual log files in production
        # For now, return sample log data
        sample_logs = [
            {
                "timestamp": datetime.now().isoformat(),
                "level": "INFO",
                "message": "Portfolio rebalancing completed",
                "component": "portfolio_manager"
            },
            {
                "timestamp": (datetime.now() - timedelta(minutes=5)).isoformat(),
                "level": "WARNING",
                "message": "High portfolio risk detected",
                "component": "risk_manager"
            },
            {
                "timestamp": (datetime.now() - timedelta(minutes=10)).isoformat(),
                "level": "INFO",
                "message": "AI analysis completed for 15 candidates",
                "component": "decision_engine"
            }
        ]

        return {
            "logs": sample_logs[:limit],
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting recent logs: {e}")
        raise HTTPException(status_code=500, detail=str(e))
