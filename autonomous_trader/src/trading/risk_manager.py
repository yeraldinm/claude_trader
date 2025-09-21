"""Risk management system for trading operations."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
import numpy as np

from config.settings import settings
from core.state_manager import state_manager
from .alpaca_client import alpaca_client
from .portfolio_manager import portfolio_manager

logger = logging.getLogger(__name__)


class RiskManager:
    """Comprehensive risk management for trading operations."""

    def __init__(self):
        self.portfolio_manager = portfolio_manager
        self.alpaca_client = alpaca_client

        # Risk limits
        self.max_portfolio_risk = settings.max_portfolio_risk
        self.max_position_size = settings.max_position_size
        self.max_daily_loss = settings.max_daily_loss
        self.max_drawdown = settings.max_drawdown
        self.min_cash_reserve = settings.cash_reserve_percentage

        # Risk state
        self.risk_breaches = 0
        self.consecutive_losses = 0
        self.last_risk_check = None

    async def validate_trade_request(
        self,
        symbol: str,
        quantity: float,
        side: str,
        price: Optional[float] = None,
        portfolio_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Validate a trade request against risk limits."""

        try:
            # Get portfolio context if not provided
            if portfolio_context is None:
                portfolio_context = await self.portfolio_manager.get_portfolio_context()

            if not portfolio_context:
                return {
                    'approved': False,
                    'reason': 'Cannot get portfolio context',
                    'risk_score': 100
                }

            # Get current price if not provided
            if price is None:
                from data.data_manager import data_manager
                quote_data = await data_manager.get_comprehensive_market_data(symbol)
                price = float(quote_data.get('quote', {}).get('price', 0))

            if price == 0:
                return {
                    'approved': False,
                    'reason': 'Invalid price data',
                    'risk_score': 100
                }

            # Calculate trade value
            trade_value = quantity * price
            total_value = portfolio_context.get('total_value', 10000)

            # Risk checks
            checks = {
                'position_size': self._check_position_size(trade_value, total_value),
                'portfolio_risk': self._check_portfolio_risk(trade_value, portfolio_context),
                'daily_loss': self._check_daily_loss_limit(portfolio_context),
                'drawdown': self._check_drawdown_limit(portfolio_context),
                'liquidity': await self._check_liquidity(symbol, quantity),
                'cash_reserve': self._check_cash_reserve(trade_value, portfolio_context),
                'concentration': self._check_concentration(symbol, trade_value, portfolio_context),
                'volatility': await self._check_volatility(symbol, portfolio_context)
            }

            # Calculate overall risk score
            risk_score = self._calculate_risk_score(checks)

            # Determine if trade is approved
            approved = all(check['passed'] for check in checks.values())

            result = {
                'approved': approved,
                'risk_score': risk_score,
                'risk_level': self._get_risk_level(risk_score),
                'checks': checks,
                'recommendations': self._get_risk_recommendations(checks, approved),
                'timestamp': datetime.now().isoformat()
            }

            if not approved:
                result['reason'] = self._get_denial_reason(checks)

            return result

        except Exception as e:
            logger.error(f"Error validating trade request: {e}")
            return {
                'approved': False,
                'reason': f'Risk validation error: {e}',
                'risk_score': 100
            }

    def _check_position_size(self, trade_value: float, total_value: float) -> Dict[str, Any]:
        """Check if position size is within limits."""

        position_size = trade_value / total_value

        return {
            'passed': position_size <= self.max_position_size,
            'current': position_size,
            'limit': self.max_position_size,
            'message': f"Position size: {position_size:.2%} (limit: {self.max_position_size:.2%})"
        }

    def _check_portfolio_risk(self, trade_value: float, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check portfolio risk limits."""

        total_value = portfolio_context.get('total_value', 10000)
        current_drawdown = portfolio_context.get('risk_metrics', {}).get('current_drawdown', 0)

        # Estimate additional risk from this trade
        additional_risk = (trade_value / total_value) * (1 + current_drawdown)

        total_risk = portfolio_context.get('risk_metrics', {}).get('volatility', 0) + additional_risk

        return {
            'passed': total_risk <= self.max_portfolio_risk,
            'current': total_risk,
            'limit': self.max_portfolio_risk,
            'message': f"Portfolio risk: {total_risk:.2%} (limit: {self.max_portfolio_risk:.2%})"
        }

    def _check_daily_loss_limit(self, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check daily loss limits."""

        daily_pnl = portfolio_context.get('risk_metrics', {}).get('daily_pnl', 0)
        total_value = portfolio_context.get('total_value', 10000)

        loss_ratio = abs(daily_pnl) / total_value

        return {
            'passed': loss_ratio <= self.max_daily_loss,
            'current': loss_ratio,
            'limit': self.max_daily_loss,
            'message': f"Daily loss: {loss_ratio:.2%} (limit: {self.max_daily_loss:.2%})"
        }

    def _check_drawdown_limit(self, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check drawdown limits."""

        current_drawdown = portfolio_context.get('risk_metrics', {}).get('current_drawdown', 0)

        return {
            'passed': current_drawdown <= self.max_drawdown,
            'current': current_drawdown,
            'limit': self.max_drawdown,
            'message': f"Drawdown: {current_drawdown:.2%} (limit: {self.max_drawdown:.2%})"
        }

    async def _check_liquidity(self, symbol: str, quantity: float) -> Dict[str, Any]:
        """Check if there's sufficient liquidity for the trade."""

        try:
            # Get recent trading volume
            from data.data_manager import data_manager
            quote_data = await data_manager.get_comprehensive_market_data(symbol)

            volume = quote_data.get('quote', {}).get('volume', 0)

            # Check if trade size is reasonable compared to daily volume
            max_trade_pct = 0.1  # Max 10% of daily volume

            return {
                'passed': quantity <= volume * max_trade_pct,
                'current': quantity / (volume * max_trade_pct) if volume > 0 else 0,
                'limit': 1.0,
                'message': f"Trade size vs volume: {(quantity / volume):.2%} (limit: {max_trade_pct:.2%})"
            }

        except Exception:
            return {
                'passed': True,  # Assume sufficient liquidity if we can't check
                'current': 0,
                'limit': 1.0,
                'message': 'Liquidity check unavailable'
            }

    def _check_cash_reserve(self, trade_value: float, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check cash reserve requirements."""

        total_value = portfolio_context.get('total_value', 10000)
        cash_balance = portfolio_context.get('cash_balance', 0)

        # For buy orders, check if we have enough cash
        cash_after_trade = cash_balance - trade_value
        cash_reserve_needed = total_value * self.min_cash_reserve
        cash_reserve_after = cash_after_trade

        return {
            'passed': cash_reserve_after >= cash_reserve_needed,
            'current': cash_reserve_after / total_value,
            'limit': self.min_cash_reserve,
            'message': f"Cash reserve after trade: {(cash_reserve_after / total_value):.2%} (min: {self.min_cash_reserve:.2%})"
        }

    def _check_concentration(self, symbol: str, trade_value: float, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check position concentration limits."""

        total_value = portfolio_context.get('total_value', 10000)
        positions = portfolio_context.get('positions', [])

        # Find current position in this symbol
        current_position = next((pos for pos in positions if pos['symbol'] == symbol), None)
        current_value = float(current_position['market_value']) if current_position else 0

        new_total_value = current_value + trade_value
        concentration = new_total_value / total_value

        return {
            'passed': concentration <= self.max_position_size,
            'current': concentration,
            'limit': self.max_position_size,
            'message': f"Position concentration: {concentration:.2%} (limit: {self.max_position_size:.2%})"
        }

    async def _check_volatility(self, symbol: str, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check volatility risk."""

        try:
            # Get historical volatility (simplified)
            total_value = portfolio_context.get('total_value', 10000)
            volatility = portfolio_context.get('risk_metrics', {}).get('volatility', 0)

            # For small-cap stocks, allow higher volatility but set reasonable limits
            max_volatility = 0.3  # 30% volatility limit

            return {
                'passed': volatility <= max_volatility,
                'current': volatility,
                'limit': max_volatility,
                'message': f"Portfolio volatility: {volatility:.2%} (limit: {max_volatility:.2%})"
            }

        except Exception:
            return {
                'passed': True,
                'current': 0,
                'limit': 0.3,
                'message': 'Volatility check unavailable'
            }

    def _calculate_risk_score(self, checks: Dict[str, Dict[str, Any]]) -> float:
        """Calculate overall risk score from individual checks."""

        total_score = 0
        check_count = 0

        for check_name, check_result in checks.items():
            if 'current' in check_result and 'limit' in check_result:
                current = check_result['current']
                limit = check_result['limit']

                if limit > 0:
                    # Calculate risk contribution (0-100)
                    if check_result['passed']:
                        score = min((current / limit) * 50, 50)  # Max 50 for passing
                    else:
                        score = 50 + min((current / limit) * 50, 50)  # 50-100 for failing

                    total_score += score
                    check_count += 1

        return total_score / check_count if check_count > 0 else 100

    def _get_risk_level(self, risk_score: float) -> str:
        """Get risk level based on score."""

        if risk_score < 30:
            return 'Low'
        elif risk_score < 60:
            return 'Medium'
        elif risk_score < 80:
            return 'High'
        else:
            return 'Very High'

    def _get_risk_recommendations(self, checks: Dict[str, Dict[str, Any]], approved: bool) -> List[str]:
        """Get risk management recommendations."""

        recommendations = []

        if not approved:
            recommendations.append("Trade rejected due to risk limits")

        for check_name, check_result in checks.items():
            if not check_result['passed']:
                recommendations.append(f"Risk issue: {check_result['message']}")

        # Add general recommendations
        if any(not check['passed'] for check in checks.values()):
            recommendations.extend([
                "Reduce position size",
                "Increase cash reserves",
                "Diversify portfolio",
                "Review risk parameters"
            ])

        return recommendations

    def _get_denial_reason(self, checks: Dict[str, Dict[str, Any]]) -> str:
        """Get the main reason for trade denial."""

        failed_checks = [name for name, check in checks.items() if not check['passed']]

        if 'position_size' in failed_checks:
            return 'Position size exceeds limits'
        elif 'portfolio_risk' in failed_checks:
            return 'Portfolio risk too high'
        elif 'daily_loss' in failed_checks:
            return 'Daily loss limit exceeded'
        elif 'drawdown' in failed_checks:
            return 'Drawdown limit exceeded'
        else:
            return 'Risk management violation'

    async def monitor_portfolio_risk(self) -> Dict[str, Any]:
        """Monitor portfolio risk in real-time."""

        try:
            portfolio_context = await self.portfolio_manager.get_portfolio_context()

            if not portfolio_context:
                return {'status': 'error', 'message': 'Cannot get portfolio data'}

            # Check all risk limits
            risk_checks = {
                'portfolio_risk': self._check_portfolio_risk(0, portfolio_context),
                'daily_loss': self._check_daily_loss_limit(portfolio_context),
                'drawdown': self._check_drawdown_limit(portfolio_context),
                'cash_reserve': self._check_cash_reserve(0, portfolio_context)
            }

            # Determine overall risk status
            risk_score = self._calculate_risk_score(risk_checks)
            risk_level = self._get_risk_level(risk_score)

            # Check for risk breaches
            breaches = [name for name, check in risk_checks.items() if not check['passed']]

            result = {
                'risk_score': risk_score,
                'risk_level': risk_level,
                'breaches': breaches,
                'checks': risk_checks,
                'timestamp': datetime.now().isoformat(),
                'recommendations': []
            }

            # Handle risk breaches
            if breaches:
                await self._handle_risk_breach(breaches, portfolio_context)

                if risk_level in ['High', 'Very High']:
                    result['recommendations'].append('Consider reducing risk exposure')
                    result['recommendations'].append('Review position sizes')

            return result

        except Exception as e:
            logger.error(f"Error monitoring portfolio risk: {e}")
            return {
                'status': 'error',
                'message': str(e),
                'timestamp': datetime.now().isoformat()
            }

    async def _handle_risk_breach(self, breaches: List[str], portfolio_context: Dict[str, Any]):
        """Handle risk limit breaches."""

        self.risk_breaches += 1

        # Update state manager
        await state_manager.update_state(risk_breaches=self.risk_breaches)

        # Log the breach
        from core.events import event_manager, EventType
        await event_manager.publish(
            EventType.RISK_LIMIT_BREACHED,
            data={
                'breaches': breaches,
                'portfolio_value': portfolio_context.get('total_value', 0),
                'timestamp': datetime.now().isoformat()
            },
            source="risk_manager"
        )

        logger.warning(f"Risk breach detected: {breaches}")

        # Take automatic actions for severe breaches
        if 'drawdown' in breaches or 'portfolio_risk' in breaches:
            # Reduce trading activity
            await state_manager.update_state(trading_enabled=False)

            # Emergency notification
            await event_manager.publish(
                EventType.EMERGENCY_STOP,
                data={
                    'reason': 'Risk limits breached',
                    'breaches': breaches,
                    'timestamp': datetime.now().isoformat()
                },
                source="risk_manager"
            )

    async def get_risk_report(self) -> Dict[str, Any]:
        """Generate comprehensive risk report."""

        try:
            portfolio_context = await self.portfolio_manager.get_portfolio_context()
            risk_monitoring = await self.monitor_portfolio_risk()

            # Get additional risk metrics
            performance = await self.portfolio_manager.get_portfolio_performance()

            return {
                'summary': {
                    'overall_risk_score': risk_monitoring.get('risk_score', 100),
                    'risk_level': risk_monitoring.get('risk_level', 'Unknown'),
                    'active_breaches': len(risk_monitoring.get('breaches', [])),
                    'trading_enabled': True  # Would check state manager
                },
                'current_limits': {
                    'max_portfolio_risk': self.max_portfolio_risk,
                    'max_position_size': self.max_position_size,
                    'max_daily_loss': self.max_daily_loss,
                    'max_drawdown': self.max_drawdown,
                    'min_cash_reserve': self.min_cash_reserve
                },
                'portfolio_metrics': portfolio_context.get('risk_metrics', {}),
                'performance': performance,
                'breaches': risk_monitoring.get('breaches', []),
                'recommendations': risk_monitoring.get('recommendations', []),
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error generating risk report: {e}")
            return {
                'status': 'error',
                'message': str(e),
                'timestamp': datetime.now().isoformat()
            }


# Global risk manager instance
risk_manager = RiskManager()
