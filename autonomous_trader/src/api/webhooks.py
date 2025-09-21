"""Webhook endpoints for autonomous trading operations."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from fastapi import APIRouter, Request, HTTPException, BackgroundTasks, Depends
from pydantic import BaseModel, Field
import hmac
import hashlib

import sys
from pathlib import Path

# Add parent directories to Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.settings import settings
from src.core.state_manager import state_manager
from src.trading.alpaca_client import alpaca_client
from src.trading.portfolio_manager import portfolio_manager
from src.data.small_cap_screener import small_cap_screener
from src.ai.decision_engine import decision_engine
from src.api.middleware.security import security_manager

logger = logging.getLogger(__name__)

router = APIRouter()


class TradingTrigger(BaseModel):
    """Webhook trigger model."""

    action: str = Field(..., description="Action to trigger")
    parameters: Dict[str, Any] = Field(default_factory=dict, description="Action parameters")
    passphrase: str = Field(..., description="Webhook passphrase")
    correlation_id: Optional[str] = Field(None, description="Request correlation ID")


class WebhookSecurity:
    """Webhook security validation."""

    def __init__(self):
        self.required_passphrase = settings.webhook_passphrase

    async def verify_passphrase(self, passphrase: str) -> bool:
        """Verify webhook passphrase."""

        if settings.debug:
            return True  # Allow any passphrase in development

        return hmac.compare_digest(passphrase, self.required_passphrase)


webhook_security = WebhookSecurity()


@router.post("/daily-trigger")
async def daily_trading_trigger(
    trigger: TradingTrigger,
    background_tasks: BackgroundTasks,
    request: Request,
    security_verified: bool = Depends(webhook_security.verify_passphrase)
):
    """Daily webhook trigger for autonomous trading decisions."""

    # Verify passphrase
    if not await webhook_security.verify_passphrase(trigger.passphrase):
        raise HTTPException(status_code=401, detail="Invalid passphrase")

    # Validate market is open
    if not _is_market_open():
        return {"status": "market_closed", "message": "Market is currently closed"}

    # Route to appropriate handler
    if trigger.action == "daily_analysis":
        background_tasks.add_task(
            execute_daily_analysis,
            trigger.parameters,
            trigger.correlation_id
        )
    elif trigger.action == "rebalance_portfolio":
        background_tasks.add_task(
            execute_portfolio_rebalance,
            trigger.parameters,
            trigger.correlation_id
        )
    elif trigger.action == "risk_check":
        background_tasks.add_task(
            execute_risk_assessment,
            trigger.parameters,
            trigger.correlation_id
        )
    elif trigger.action == "emergency_stop":
        background_tasks.add_task(
            execute_emergency_stop,
            trigger.parameters,
            trigger.correlation_id
        )
    else:
        raise HTTPException(status_code=400, detail=f"Invalid action: {trigger.action}")

    return {
        "status": "accepted",
        "action": trigger.action,
        "correlation_id": trigger.correlation_id,
        "timestamp": datetime.now().isoformat()
    }


@router.post("/manual-trigger")
async def manual_trigger(
    trigger: TradingTrigger,
    background_tasks: BackgroundTasks,
    request: Request,
    security_verified: bool = Depends(security_manager.verify_api_key)
):
    """Manual trigger for trading operations (requires authentication)."""

    # Route to appropriate handler
    if trigger.action == "daily_analysis":
        background_tasks.add_task(
            execute_daily_analysis,
            trigger.parameters,
            trigger.correlation_id
        )
    elif trigger.action == "rebalance_portfolio":
        background_tasks.add_task(
            execute_portfolio_rebalance,
            trigger.parameters,
            trigger.correlation_id
        )
    elif trigger.action == "risk_check":
        background_tasks.add_task(
            execute_risk_assessment,
            trigger.parameters,
            trigger.correlation_id
        )
    else:
        raise HTTPException(status_code=400, detail=f"Invalid action: {trigger.action}")

    return {
        "status": "accepted",
        "action": trigger.action,
        "correlation_id": trigger.correlation_id,
        "timestamp": datetime.now().isoformat()
    }


@router.get("/status")
async def webhook_status():
    """Get webhook system status."""

    try:
        system_state = await state_manager.get_state()

        return {
            "webhooks_enabled": True,
            "last_trigger": system_state.last_ai_analysis.isoformat() if system_state.last_ai_analysis else None,
            "trading_enabled": system_state.trading_enabled,
            "emergency_stop": system_state.emergency_stop,
            "timestamp": datetime.now().isoformat()
        }

    except Exception as e:
        logger.error(f"Error getting webhook status: {e}")
        raise HTTPException(status_code=500, detail=str(e))


# Background task functions
async def execute_daily_analysis(parameters: Dict[str, Any], correlation_id: Optional[str] = None):
    """Execute daily market analysis."""

    logger.info(f"Starting daily analysis (correlation_id: {correlation_id})")

    try:
        # Update state
        await state_manager.update_state(
            last_ai_analysis=datetime.now(),
            ai_decision_count=0
        )

        # Get portfolio context
        portfolio_context = await portfolio_manager.get_portfolio_context()

        # Screen small-cap universe
        candidates = await small_cap_screener.screen_universe(max_candidates=50)

        # Analyze candidates with AI
        trading_decisions = []
        for candidate in candidates[:20]:  # Limit to top 20
            try:
                # Get comprehensive market data
                market_data = await _get_candidate_data(candidate)

                if market_data:
                    # Make trading decision
                    decision = await decision_engine.get_trading_decision(
                        candidate['symbol'],
                        market_data,
                        portfolio_context
                    )

                    if decision and decision['confidence'] > 60:  # High confidence only
                        trading_decisions.append(decision)

            except Exception as e:
                logger.error(f"Error analyzing {candidate['symbol']}: {e}")
                continue

        # Execute high-confidence trades
        executed_trades = await _execute_trading_decisions(trading_decisions)

        # Update portfolio
        await portfolio_manager._update_portfolio_state(portfolio_context, executed_trades)

        # Log results
        await _log_daily_results(trading_decisions, executed_trades)

        logger.info(f"Daily analysis completed: {len(executed_trades)} trades executed")

    except Exception as e:
        logger.error(f"Daily analysis failed: {e}")
        await state_manager.record_error(f"Daily analysis error: {e}")


async def execute_portfolio_rebalance(parameters: Dict[str, Any], correlation_id: Optional[str] = None):
    """Execute portfolio rebalancing."""

    logger.info(f"Starting portfolio rebalancing (correlation_id: {correlation_id})")

    try:
        # Get current positions
        positions = await alpaca_client.get_positions()
        portfolio_context = await portfolio_manager.get_portfolio_context()

        # Calculate target allocations based on AI decisions
        target_allocations = await _calculate_target_allocations(positions, portfolio_context)

        # Execute rebalancing
        result = await portfolio_manager.rebalance_portfolio(
            target_allocations,
            execution_mode=parameters.get('execution_mode', 'gradual')
        )

        logger.info(f"Portfolio rebalancing completed: {result}")

    except Exception as e:
        logger.error(f"Portfolio rebalancing failed: {e}")
        await state_manager.record_error(f"Rebalancing error: {e}")


async def execute_risk_assessment(parameters: Dict[str, Any], correlation_id: Optional[str] = None):
    """Execute risk assessment."""

    logger.info(f"Starting risk assessment (correlation_id: {correlation_id})")

    try:
        from trading.risk_manager import risk_manager

        risk_report = await risk_manager.get_risk_report()

        # Check if risk levels require action
        if risk_report['summary']['risk_level'] in ['High', 'Very High']:
            logger.warning(f"High risk detected: {risk_report['summary']}")
            await state_manager.record_warning(f"High risk level: {risk_report['summary']['risk_score']}")

            # Consider reducing position sizes or stopping trading
            if risk_report['summary']['risk_score'] > 80:
                await state_manager.set_emergency_stop(
                    True,
                    f"Risk score {risk_report['summary']['risk_score']} exceeds threshold"
                )

        logger.info(f"Risk assessment completed: {risk_report['summary']['risk_level']}")

    except Exception as e:
        logger.error(f"Risk assessment failed: {e}")
        await state_manager.record_error(f"Risk assessment error: {e}")


async def execute_emergency_stop(parameters: Dict[str, Any], correlation_id: Optional[str] = None):
    """Execute emergency stop."""

    logger.info(f"Executing emergency stop (correlation_id: {correlation_id})")

    try:
        reason = parameters.get('reason', 'Manual emergency stop triggered')

        await state_manager.set_emergency_stop(True, reason)

        # Cancel all pending orders
        await alpaca_client._cancel_all_orders()

        logger.info(f"Emergency stop executed: {reason}")

    except Exception as e:
        logger.error(f"Emergency stop failed: {e}")
        await state_manager.record_error(f"Emergency stop error: {e}")


# Helper functions
def _is_market_open() -> bool:
    """Check if market is currently open."""

    try:
        # This would check the actual market clock
        # For now, assume market is open during normal hours
        now = datetime.now()
        return now.weekday() < 5 and 9 <= now.hour <= 16  # Mon-Fri, 9AM-4PM
    except Exception:
        return True  # Assume open if can't check


async def _get_candidate_data(candidate: Dict[str, Any]) -> Dict[str, Any]:
    """Get comprehensive data for a candidate."""

    try:
        from data.data_manager import data_manager

        return await data_manager.get_comprehensive_market_data(
            candidate['symbol'],
            include_fundamentals=True,
            include_technicals=True
        )

    except Exception as e:
        logger.error(f"Error getting candidate data: {e}")
        return {}


async def _execute_trading_decisions(decisions: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Execute high-confidence trading decisions."""

    executed_trades = []

    for decision in decisions:
        try:
            if decision['decision_type'] == 'BUY' and decision['confidence'] > 75:
                # Execute buy order
                order_result = await alpaca_client.submit_order_with_risk_check(
                    symbol=decision['symbol'],
                    qty=100,  # Placeholder quantity
                    side='BUY',
                    risk_checks={
                        'position_size': decision['position_size'] / 100,
                        'liquidity': True
                    }
                )

                if order_result.get('success'):
                    executed_trades.append({
                        'symbol': decision['symbol'],
                        'decision': decision,
                        'order': order_result.get('order'),
                        'success': True
                    })

            elif decision['decision_type'] == 'SELL' and decision['confidence'] > 75:
                # Execute sell order (simplified)
                executed_trades.append({
                    'symbol': decision['symbol'],
                    'decision': decision,
                    'success': False,  # Would implement actual selling logic
                    'message': 'Sell orders not implemented in this version'
                })

        except Exception as e:
            logger.error(f"Error executing decision for {decision['symbol']}: {e}")
            continue

    return executed_trades


async def _calculate_target_allocations(positions: List[Dict[str, Any]], portfolio_context: Dict[str, Any]) -> Dict[str, Dict[str, Any]]:
    """Calculate target portfolio allocations."""

    # Simplified allocation - equal weight for now
    if not positions:
        return {}

    total_value = portfolio_context.get('total_value', 10000)
    equal_weight = 1.0 / len(positions)

    targets = {}
    for position in positions:
        symbol = position['symbol']
        targets[symbol] = {
            'target_weight': min(equal_weight, settings.max_position_size),
            'current_weight': float(position['market_value']) / total_value if total_value > 0 else 0,
            'target_value': total_value * min(equal_weight, settings.max_position_size)
        }

    return targets


async def _log_daily_results(decisions: List[Dict[str, Any]], executed_trades: List[Dict[str, Any]]):
    """Log daily trading results."""

    try:
        # This would save to database in a real implementation
        logger.info(f"Daily results: {len(decisions)} decisions, {len(executed_trades)} trades executed")

        # Update state manager with results
        await state_manager.update_state(
            ai_decision_count=len(decisions),
            daily_trade_count=len(executed_trades)
        )

    except Exception as e:
        logger.error(f"Error logging daily results: {e}")
