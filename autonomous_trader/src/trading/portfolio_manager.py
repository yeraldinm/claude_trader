"""Portfolio management and rebalancing system."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
import numpy as np

from config.settings import settings
from core.state_manager import state_manager
from .alpaca_client import alpaca_client
from data.data_manager import data_manager

logger = logging.getLogger(__name__)


class PortfolioManager:
    """Manages portfolio positions and rebalancing."""

    def __init__(self):
        self.alpaca_client = alpaca_client
        self.data_manager = data_manager
        self.target_allocation = {}
        self.rebalance_threshold = settings.rebalance_threshold

    async def initialize(self):
        """Initialize portfolio manager."""
        await self.alpaca_client.initialize()
        await self.data_manager.initialize(None)  # Will be set later

        # Set initial target allocation (equal weight by default)
        await self._set_initial_targets()

        logger.info("Portfolio manager initialized")

    async def _set_initial_targets(self):
        """Set initial portfolio targets."""
        try:
            positions = await self.alpaca_client.get_positions()

            if positions:
                total_value = sum(float(pos['market_value']) for pos in positions)
                equal_weight = 1.0 / len(positions)

                for position in positions:
                    symbol = position['symbol']
                    self.target_allocation[symbol] = {
                        'target_weight': min(equal_weight, settings.max_position_size),
                        'current_weight': float(position['market_value']) / total_value,
                        'last_rebalanced': datetime.now()
                    }

        except Exception as e:
            logger.error(f"Error setting initial targets: {e}")

    async def get_portfolio_context(self) -> Dict[str, Any]:
        """Get current portfolio context for AI analysis."""

        try:
            # Get account info and positions
            portfolio_summary = await self.alpaca_client.get_portfolio_summary()

            if not portfolio_summary:
                return {
                    'total_value': 10000,  # Default paper trading amount
                    'cash_balance': 10000,
                    'position_count': 0,
                    'positions': []
                }

            account = portfolio_summary.get('account', {})
            positions = portfolio_summary.get('positions', [])
            summary = portfolio_summary.get('summary', {})

            # Calculate additional metrics - prefer account data over summary
            total_value = float(account.get('portfolio_value', 0)) or float(summary.get('total_value', 0))
            cash_balance = float(account.get('cash', 0)) or float(summary.get('cash_balance', 0))
            positions_value = sum(float(pos.get('market_value', 0)) for pos in positions) or float(summary.get('positions_value', 0))

            if total_value == 0:
                total_value = 10000  # Default

            # Calculate position weights
            for pos in positions:
                pos['weight'] = float(pos['market_value']) / total_value if total_value > 0 else 0

            # Calculate daily P&L
            daily_pnl = sum(float(pos['unrealized_pnl'] or 0) for pos in positions)

            # Get risk metrics
            risk_metrics = await self._calculate_risk_metrics(positions)

            return {
                'total_value': total_value,
                'cash_balance': cash_balance,
                'positions_value': positions_value,
                'position_count': len(positions),
                'positions': positions,
                'account': account,
                'risk_metrics': risk_metrics,
                'summary': {
                    'total_value': total_value,
                    'cash_balance': cash_balance,
                    'positions_value': positions_value,
                    'position_count': len(positions),
                    'daily_pnl': daily_pnl,
                    'timestamp': datetime.now().isoformat()
                },
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting portfolio context: {e}")
            return {
                'total_value': 10000,
                'cash_balance': 10000,
                'position_count': 0,
                'positions': [],
                'error': str(e)
            }

    async def _calculate_risk_metrics(self, positions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Calculate portfolio risk metrics."""

        try:
            if not positions:
                return {
                    'current_drawdown': 0,
                    'daily_pnl': 0,
                    'beta': 1.0,
                    'volatility': 0,
                    'sharpe_ratio': 0,
                    'max_drawdown': 0
                }

            # Calculate position values and weights
            total_value = sum(float(pos['market_value']) for pos in positions)
            position_values = [float(pos['market_value']) for pos in positions]
            weights = [val / total_value for val in position_values]

            # Simple volatility calculation (placeholder)
            volatility = np.std(weights) if len(weights) > 1 else 0

            # Calculate unrealized P&L
            daily_pnl = sum(float(pos['unrealized_pnl'] or 0) for pos in positions)

            # Calculate drawdown (simplified)
            current_drawdown = 0
            for pos in positions:
                if float(pos['unrealized_pnl'] or 0) < 0:
                    current_drawdown += abs(float(pos['unrealized_pnl'] or 0))

            return {
                'current_drawdown': current_drawdown / total_value if total_value > 0 else 0,
                'daily_pnl': daily_pnl,
                'beta': 1.0,  # Placeholder - would need market correlation
                'volatility': volatility,
                'sharpe_ratio': 0,  # Placeholder - needs more calculation
                'max_drawdown': current_drawdown / total_value if total_value > 0 else 0
            }

        except Exception as e:
            logger.error(f"Error calculating risk metrics: {e}")
            return {}

    async def rebalance_portfolio(
        self,
        target_allocations: Dict[str, Dict[str, Any]],
        execution_mode: str = 'gradual'  # 'gradual' or 'immediate'
    ) -> Dict[str, Any]:
        """Rebalance portfolio to target allocations."""

        try:
            logger.info("Starting portfolio rebalancing")

            # Get current positions
            current_positions = await self.alpaca_client.get_positions()
            current_portfolio = await self.get_portfolio_context()

            if not current_portfolio:
                return {'success': False, 'reason': 'Cannot get portfolio data'}

            # Calculate required trades
            trades_needed = await self._calculate_rebalancing_trades(
                current_positions, target_allocations, current_portfolio
            )

            if not trades_needed:
                logger.info("No rebalancing trades needed")
                return {
                    'success': True,
                    'message': 'Portfolio already balanced',
                    'trades_needed': 0
                }

            # Execute trades based on mode
            if execution_mode == 'immediate':
                results = await self._execute_rebalancing_trades(trades_needed)
            else:
                results = await self._execute_gradual_rebalancing(trades_needed)

            # Update portfolio state
            await self._update_portfolio_state(current_portfolio, results)

            result = {
                'success': True,
                'trades_executed': len(results),
                'results': results,
                'timestamp': datetime.now().isoformat()
            }

            # Publish rebalancing event
            from core.events import event_manager, EventType
            await event_manager.publish(
                EventType.PORTFOLIO_REBALANCED,
                data=result,
                source="portfolio_manager"
            )

            logger.info(f"Portfolio rebalancing completed: {len(results)} trades")
            return result

        except Exception as e:
            logger.error(f"Error rebalancing portfolio: {e}")
            return {
                'success': False,
                'reason': str(e),
                'timestamp': datetime.now().isoformat()
            }

    async def _calculate_rebalancing_trades(
        self,
        current_positions: List[Dict[str, Any]],
        target_allocations: Dict[str, Dict[str, Any]],
        portfolio_context: Dict[str, Any]
    ) -> List[Dict[str, Any]]:
        """Calculate trades needed for rebalancing."""

        try:
            trades = []
            total_value = portfolio_context.get('total_value', 10000)

            # Convert current positions to dict for easy lookup
            current_pos_dict = {pos['symbol']: pos for pos in current_positions}

            # Process target allocations
            for symbol, target in target_allocations.items():
                target_weight = target.get('target_weight', 0)
                target_value = total_value * target_weight

                current_pos = current_pos_dict.get(symbol)
                current_value = float(current_pos['market_value']) if current_pos else 0

                # Calculate difference
                value_diff = target_value - current_value
                price_diff_pct = abs(value_diff) / total_value

                # Only trade if difference exceeds threshold
                if price_diff_pct >= self.rebalance_threshold:
                    if value_diff > 0:
                        # Need to buy more
                        action = 'BUY'
                        # Calculate quantity based on current price
                        current_price = float(current_pos['current_price']) if current_pos else 0
                        if current_price > 0:
                            qty = value_diff / current_price
                        else:
                            qty = 0
                    else:
                        # Need to sell some
                        action = 'SELL'
                        qty = abs(value_diff) / float(current_pos['current_price'])

                    if qty > 0:
                        trades.append({
                            'symbol': symbol,
                            'action': action,
                            'quantity': qty,
                            'target_value': target_value,
                            'current_value': current_value,
                            'value_diff': value_diff,
                            'reason': 'rebalancing'
                        })

            # Check for positions to sell (not in targets)
            for symbol, pos in current_pos_dict.items():
                if symbol not in target_allocations:
                    trades.append({
                        'symbol': symbol,
                        'action': 'SELL',
                        'quantity': float(pos['qty']),
                        'current_value': float(pos['market_value']),
                        'target_value': 0,
                        'value_diff': -float(pos['market_value']),
                        'reason': 'remove_from_portfolio'
                    })

            return trades

        except Exception as e:
            logger.error(f"Error calculating rebalancing trades: {e}")
            return []

    async def _execute_rebalancing_trades(self, trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute rebalancing trades immediately."""

        results = []

        for trade in trades:
            try:
                # Get current price for limit order
                current_price = await self._get_current_price(trade['symbol'])

                if current_price == 0:
                    logger.warning(f"Could not get price for {trade['symbol']}, skipping")
                    continue

                # Set limit price slightly better than current
                if trade['action'] == 'BUY':
                    limit_price = current_price * 1.02  # 2% above current
                else:
                    limit_price = current_price * 0.98  # 2% below current

                # Submit order
                order_result = await self.alpaca_client.submit_order_with_risk_check(
                    symbol=trade['symbol'],
                    qty=trade['quantity'],
                    side=trade['action'],
                    risk_checks={
                        'position_size': abs(trade['value_diff']) / 10000,  # Simplified
                        'liquidity': True  # Assume sufficient liquidity
                    }
                )

                if order_result.get('success'):
                    results.append({
                        'trade': trade,
                        'order': order_result.get('order'),
                        'success': True
                    })
                else:
                    results.append({
                        'trade': trade,
                        'error': order_result.get('reason'),
                        'success': False
                    })

                # Small delay between orders
                await asyncio.sleep(0.5)

            except Exception as e:
                logger.error(f"Error executing rebalancing trade for {trade['symbol']}: {e}")
                results.append({
                    'trade': trade,
                    'error': str(e),
                    'success': False
                })

        return results

    async def _execute_gradual_rebalancing(self, trades: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Execute rebalancing trades gradually over time."""

        # For now, just execute immediately
        # In production, this would spread trades over time
        return await self._execute_rebalancing_trades(trades)

    async def _get_current_price(self, symbol: str) -> float:
        """Get current price for a symbol."""

        try:
            quote = await self.data_manager.get_comprehensive_market_data(
                symbol,
                include_fundamentals=False,
                include_technicals=False
            )

            return float(quote.get('quote', {}).get('price', 0))

        except Exception as e:
            logger.error(f"Error getting price for {symbol}: {e}")
            return 0

    async def _update_portfolio_state(
        self,
        portfolio_context: Dict[str, Any],
        rebalance_results: List[Dict[str, Any]]
    ):
        """Update portfolio state after rebalancing."""

        try:
            # Update state manager
            await state_manager.update_portfolio_metrics({
                'total_value': portfolio_context.get('total_value', 0),
                'cash_balance': portfolio_context.get('cash_balance', 0),
                'positions_count': portfolio_context.get('position_count', 0),
                'current_drawdown': portfolio_context.get('risk_metrics', {}).get('current_drawdown', 0)
            })

            # Record rebalancing activity
            successful_trades = sum(1 for r in rebalance_results if r.get('success', False))

            await state_manager.update_state(
                last_rebalance_time=datetime.now(),
                rebalance_trades_executed=successful_trades
            )

        except Exception as e:
            logger.error(f"Error updating portfolio state: {e}")

    async def optimize_portfolio_allocation(
        self,
        symbols: List[str],
        method: str = 'equal_weight'
    ) -> Dict[str, float]:
        """Optimize portfolio allocation using different methods."""

        try:
            if method == 'equal_weight':
                equal_weight = 1.0 / len(symbols)
                return {symbol: min(equal_weight, settings.max_position_size) for symbol in symbols}

            elif method == 'market_cap_weighted':
                # Weight by market cap (simplified)
                weights = {}
                total_cap = 0

                # This would require market cap data
                # For now, fall back to equal weight
                return await self.optimize_portfolio_allocation(symbols, 'equal_weight')

            elif method == 'risk_parity':
                # Risk parity weighting
                # This would require volatility calculations
                # For now, fall back to equal weight
                return await self.optimize_portfolio_allocation(symbols, 'equal_weight')

            else:
                logger.warning(f"Unknown optimization method: {method}")
                return await self.optimize_portfolio_allocation(symbols, 'equal_weight')

        except Exception as e:
            logger.error(f"Error optimizing portfolio allocation: {e}")
            return {}

    async def get_portfolio_performance(self, days: int = 30) -> Dict[str, Any]:
        """Get portfolio performance metrics."""

        try:
            # This is a placeholder - would need historical portfolio snapshots
            # For now, return basic metrics from current state

            portfolio_context = await self.get_portfolio_context()

            return {
                'total_return': 0,  # Would calculate from historical data
                'daily_pnl': portfolio_context.get('risk_metrics', {}).get('daily_pnl', 0),
                'current_drawdown': portfolio_context.get('risk_metrics', {}).get('current_drawdown', 0),
                'volatility': portfolio_context.get('risk_metrics', {}).get('volatility', 0),
                'sharpe_ratio': portfolio_context.get('risk_metrics', {}).get('sharpe_ratio', 0),
                'win_rate': 0,  # Would calculate from trade history
                'total_trades': 0,  # Would get from trade history
                'period_days': days,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting portfolio performance: {e}")
            return {}


# Global portfolio manager instance
portfolio_manager = PortfolioManager()
