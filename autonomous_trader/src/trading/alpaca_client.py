"""Alpaca trading API client integration."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
import uuid

from alpaca.trading.client import TradingClient
from alpaca.trading.requests import MarketOrderRequest, LimitOrderRequest
from alpaca.trading.enums import OrderSide, TimeInForce
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.data.requests import StockLatestQuoteRequest
import sys
from pathlib import Path

# Add parent directories to Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from config.settings import settings
from src.core.events import event_manager, EventType

logger = logging.getLogger(__name__)


class AlpacaTradingClient:
    """Client for Alpaca trading API."""

    def __init__(self):
        self.api_key = getattr(settings, 'alpaca_api_key', None) or 'demo_key'
        self.api_secret = getattr(settings, 'alpaca_secret_key', None) or 'demo_secret'
        self.base_url = getattr(settings, 'alpaca_base_url', 'https://paper-api.alpaca.markets')

        self.trading_client = None
        self.data_client = None
        self._account_info = None
        self._last_update = None
        self._initialized = False

        # Try to initialize clients, but don't fail if credentials are missing
        try:
            if self.api_key != 'demo_key' and self.api_secret != 'demo_secret':
                self.trading_client = TradingClient(
                    api_key=self.api_key,
                    secret_key=self.api_secret,
                    paper=True  # Always use paper trading for safety
                )

                self.data_client = StockHistoricalDataClient(
                    api_key=self.api_key,
                    secret_key=self.api_secret
                )
                self._initialized = True
                logger.info("Alpaca clients initialized successfully")
            else:
                logger.warning("Alpaca API credentials not configured - running in demo mode")
        except Exception as e:
            logger.error(f"Failed to initialize Alpaca clients: {e}")
            logger.warning("Running in demo mode without live trading capabilities")

    async def initialize(self):
        """Initialize the client."""
        try:
            if not self._initialized:
                logger.warning("Alpaca client not initialized - missing credentials")
                return False

            # Test connection
            await self.get_account_info()
            logger.info("Alpaca client initialized and tested successfully")
            return True

        except Exception as e:
            logger.error(f"Failed to initialize Alpaca client: {e}")
            return False

    async def get_account_info(self) -> Dict[str, Any]:
        """Get account information."""
        try:
            if not self._initialized or not self.trading_client:
                return {
                    'id': 'demo_account',
                    'status': 'ACTIVE',
                    'currency': 'USD',
                    'cash': 10000.0,
                    'buying_power': 10000.0,
                    'equity': 10000.0,
                    'last_equity': 10000.0,
                    'daytrade_count': 0,
                    'pattern_day_trader': False,
                    'portfolio_value': 10000.0,
                    'market_value': 0.0,
                    'unrealized_pnl': 0.0,
                    'long_market_value': 0.0,
                    'short_market_value': 0.0,
                    'timestamp': datetime.now().isoformat()
                }

            # Check if we need to update (cache for 1 minute)
            if (self._account_info and
                self._last_update and
                datetime.now() - self._last_update < timedelta(minutes=1)):
                return self._account_info

            # Use new alpaca-py client
            account = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_account
            )

            self._account_info = {
                'id': account.id,
                'status': account.status.value,
                'currency': account.currency,
                'cash': float(account.cash),
                'buying_power': float(account.buying_power),
                'equity': float(account.equity),
                'last_equity': float(account.last_equity),
                'daytrade_count': account.daytrade_count,
                'pattern_day_trader': account.pattern_day_trader,
                'portfolio_value': float(account.portfolio_value),
                'market_value': float(account.long_market_value + account.short_market_value) if account.long_market_value and account.short_market_value else 0,
                'unrealized_pnl': float(getattr(account, 'unrealized_pnl', 0)) if hasattr(account, 'unrealized_pnl') else 0,
                'long_market_value': float(account.long_market_value) if account.long_market_value else 0,
                'short_market_value': float(account.short_market_value) if account.short_market_value else 0,
                'timestamp': datetime.now().isoformat()
            }

            self._last_update = datetime.now()
            return self._account_info

        except Exception as e:
            logger.error(f"Error getting account info: {e}")
            return {}

    async def get_positions(self) -> List[Dict[str, Any]]:
        """Get all current positions."""

        try:
            if not self._initialized or not self.trading_client:
                return []  # Return empty positions for demo mode

            positions = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_all_positions
            )

            position_list = []
            for pos in positions:
                # Calculate unrealized P&L manually if not provided
                qty = Decimal(str(pos.qty))
                avg_entry_price = Decimal(str(pos.avg_entry_price))
                current_price = Decimal(str(pos.current_price))
                market_value = Decimal(str(pos.market_value))
                cost_basis = Decimal(str(pos.cost_basis))

                # Try to get unrealized P&L from Alpaca, otherwise calculate it
                unrealized_pnl = getattr(pos, 'unrealized_pnl', None)
                if unrealized_pnl is None or unrealized_pnl == 0:
                    # Calculate: market_value - cost_basis
                    unrealized_pnl = market_value - cost_basis
                else:
                    unrealized_pnl = Decimal(str(unrealized_pnl))

                # Calculate P&L percentage (return as decimal for .2% formatting)
                unrealized_pnl_percent = getattr(pos, 'unrealized_pnlpc', None)
                if unrealized_pnl_percent is None or unrealized_pnl_percent == 0:
                    if cost_basis > 0:
                        unrealized_pnl_percent = float(unrealized_pnl / cost_basis)  # Return as decimal (0.1445 for 14.45%)
                    else:
                        unrealized_pnl_percent = 0.0
                else:
                    unrealized_pnl_percent = float(unrealized_pnl_percent) / 100  # Convert from percentage to decimal

                position_dict = {
                    'symbol': pos.symbol,
                    'qty': qty,
                    'avg_entry_price': avg_entry_price,
                    'market_value': market_value,
                    'cost_basis': cost_basis,
                    'unrealized_pnl': unrealized_pnl,
                    'unrealized_pnl_percent': unrealized_pnl_percent,
                    'current_price': current_price,
                    'lastday_price': Decimal(str(pos.lastday_price)) if pos.lastday_price else None,
                    'change_today': Decimal(str(pos.change_today)) if pos.change_today else Decimal('0'),
                    'side': pos.side,
                    'timestamp': datetime.now().isoformat()
                }
                position_list.append(position_dict)

            return position_list

        except Exception as e:
            logger.error(f"Error getting positions: {e}")
            return []

    async def get_position(self, symbol: str) -> Optional[Dict[str, Any]]:
        """Get position for a specific symbol."""

        try:
            position = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_open_position, symbol
            )

            return {
                'symbol': position.symbol,
                'qty': Decimal(str(position.qty)),
                'avg_entry_price': Decimal(str(position.avg_entry_price)),
                'market_value': Decimal(str(position.market_value)),
                'cost_basis': Decimal(str(position.cost_basis)),
                'unrealized_pnl': Decimal(str(getattr(position, 'unrealized_pnl', 0))),
                'unrealized_pnl_percent': float(getattr(position, 'unrealized_pnlpc', 0)) if hasattr(position, 'unrealized_pnlpc') else 0,
                'current_price': Decimal(str(position.current_price)),
                'lastday_price': Decimal(str(position.lastday_price)) if position.lastday_price else None,
                'change_today': Decimal(str(position.change_today)) if position.change_today else Decimal('0'),
                'side': position.side,
                'timestamp': datetime.now().isoformat()
            }

        except tradeapi.rest.APIError as e:
            if e.status_code == 404:
                return None  # Position doesn't exist
            logger.error(f"Error getting position for {symbol}: {e}")
            return None
        except Exception as e:
            logger.error(f"Error getting position for {symbol}: {e}")
            return None

    async def submit_order(
        self,
        symbol: str,
        qty: float,
        side: str,
        order_type: str = 'limit',
        time_in_force: str = 'day',
        limit_price: Optional[float] = None,
        stop_price: Optional[float] = None
    ) -> Dict[str, Any]:
        """Submit a trading order."""

        try:
            order_params = {
                'symbol': symbol,
                'qty': qty,
                'side': side,
                'type': order_type,
                'time_in_force': time_in_force
            }

            if order_type == 'limit' and limit_price:
                order_params['limit_price'] = limit_price
            elif order_type == 'stop' and stop_price:
                order_params['stop_price'] = stop_price
            elif order_type == 'stop_limit' and limit_price and stop_price:
                order_params['limit_price'] = limit_price
                order_params['stop_price'] = stop_price

            # Create order request based on type
            if order_type == 'market':
                order_request = MarketOrderRequest(
                    symbol=symbol,
                    qty=quantity,
                    side=OrderSide.BUY if side == 'buy' else OrderSide.SELL,
                    time_in_force=TimeInForce.DAY
                )
            else:
                # For now, treat all other orders as market orders
                # TODO: Implement limit orders properly
                order_request = MarketOrderRequest(
                    symbol=symbol,
                    qty=quantity,
                    side=OrderSide.BUY if side == 'buy' else OrderSide.SELL,
                    time_in_force=TimeInForce.DAY
                )

            order = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.submit_order, order_request
            )

            order_dict = {
                'id': order.id,
                'symbol': order.symbol,
                'qty': Decimal(str(order.qty)),
                'side': order.side,
                'type': order.type,
                'time_in_force': order.time_in_force,
                'limit_price': Decimal(str(order.limit_price)) if order.limit_price else None,
                'stop_price': Decimal(str(order.stop_price)) if order.stop_price else None,
                'status': order.status,
                'submitted_at': order.submitted_at.isoformat() if order.submitted_at else None,
                'filled_at': order.filled_at.isoformat() if order.filled_at else None,
                'filled_qty': Decimal(str(order.filled_qty)) if order.filled_qty else Decimal('0'),
                'filled_avg_price': Decimal(str(order.filled_avg_price)) if order.filled_avg_price else None,
                'timestamp': datetime.now().isoformat()
            }

            # Publish order event
            await event_manager.publish(
                EventType.ORDER_SUBMITTED,
                data=order_dict,
                source="alpaca_client"
            )

            logger.info(f"Order submitted: {symbol} {side} {qty} @ {limit_price}")
            return order_dict

        except Exception as e:
            logger.error(f"Error submitting order for {symbol}: {e}")
            return {}

    async def cancel_order(self, order_id: str) -> bool:
        """Cancel an order."""

        try:
            result = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.cancel_order_by_id, order_id
            )

            await event_manager.publish(
                EventType.ORDER_REJECTED,
                data={'order_id': order_id, 'reason': 'cancelled'},
                source="alpaca_client"
            )

            logger.info(f"Order cancelled: {order_id}")
            return True

        except Exception as e:
            logger.error(f"Error cancelling order {order_id}: {e}")
            return False

    async def get_order_status(self, order_id: str) -> Optional[Dict[str, Any]]:
        """Get order status."""

        try:
            order = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_order_by_id, order_id
            )

            return {
                'id': order.id,
                'status': order.status,
                'filled_qty': Decimal(str(order.filled_qty)) if order.filled_qty else Decimal('0'),
                'filled_avg_price': Decimal(str(order.filled_avg_price)) if order.filled_avg_price else None,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting order status for {order_id}: {e}")
            return None

    async def get_order_history(
        self,
        status: str = None,
        limit: int = 100,
        after: datetime = None
    ) -> List[Dict[str, Any]]:
        """Get order history."""

        try:
            # Create filter for orders
            from alpaca.trading.requests import GetOrdersRequest
            from alpaca.trading.enums import QueryOrderStatus

            order_filter = GetOrdersRequest(
                status=QueryOrderStatus.ALL if status == 'all' else QueryOrderStatus.OPEN,
                limit=limit
            )

            orders = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_orders, order_filter
            )

            order_list = []
            for order in orders:
                order_dict = {
                    'id': order.id,
                    'symbol': order.symbol,
                    'qty': Decimal(str(order.qty)),
                    'side': order.side,
                    'type': order.type,
                    'status': order.status,
                    'submitted_at': order.submitted_at.isoformat() if order.submitted_at else None,
                    'filled_at': order.filled_at.isoformat() if order.filled_at else None,
                    'filled_qty': Decimal(str(order.filled_qty)) if order.filled_qty else Decimal('0'),
                    'filled_avg_price': Decimal(str(order.filled_avg_price)) if order.filled_avg_price else None,
                    'timestamp': datetime.now().isoformat()
                }
                order_list.append(order_dict)

            return order_list

        except Exception as e:
            logger.error(f"Error getting order history: {e}")
            return []

    async def get_historical_prices(
        self,
        symbol: str,
        timeframe: str = '1Day',
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get historical price data."""

        try:
            # For now, return empty data - market data will be implemented later
            # TODO: Implement proper market data fetching with new API
            bars = []

            price_list = []
            # Return empty list for now
            return price_list

        except Exception as e:
            logger.error(f"Error getting historical prices for {symbol}: {e}")
            return []

    async def get_market_clock(self) -> Dict[str, Any]:
        """Get market clock information."""

        try:
            clock = await asyncio.get_event_loop().run_in_executor(
                None, self.trading_client.get_clock
            )

            return {
                'is_open': clock.is_open,
                'next_open': clock.next_open.isoformat() if clock.next_open else None,
                'next_close': clock.next_close.isoformat() if clock.next_close else None,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting market clock: {e}")
            return {}

    def is_market_open(self) -> bool:
        """Check if market is currently open."""
        try:
            clock = self.trading_client.get_clock()
            return clock.is_open
        except Exception:
            return False


class AlpacaTradingManager:
    """Manager for Alpaca trading operations with risk management."""

    def __init__(self):
        self.client = AlpacaTradingClient()
        self._order_cache: Dict[str, Dict[str, Any]] = {}

    async def initialize(self):
        """Initialize the trading manager."""
        return await self.client.initialize()

    async def submit_order_with_risk_check(
        self,
        symbol: str,
        qty: float,
        side: str,
        risk_checks: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """Submit order with risk management checks."""

        try:
            # Perform risk checks
            if risk_checks:
                risk_approved = await self._validate_risk_checks(risk_checks)
                if not risk_approved['approved']:
                    return {
                        'success': False,
                        'reason': risk_approved['reason'],
                        'timestamp': datetime.now().isoformat()
                    }

            # Submit the order
            order = await self.client.submit_order(symbol, qty, side)

            if order:
                # Cache the order
                self._order_cache[order['id']] = order

                # Record the trade in state manager
                from core.state_manager import state_manager
                await state_manager.record_trade({
                    'symbol': symbol,
                    'side': side,
                    'quantity': qty,
                    'price': order.get('limit_price', 0),
                    'pnl': 0  # Will be updated when filled
                })

                return {
                    'success': True,
                    'order': order,
                    'timestamp': datetime.now().isoformat()
                }

            return {
                'success': False,
                'reason': 'Order submission failed',
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error submitting order with risk check: {e}")
            return {
                'success': False,
                'reason': str(e),
                'timestamp': datetime.now().isoformat()
            }

    async def _validate_risk_checks(self, risk_checks: Dict[str, Any]) -> Dict[str, Any]:
        """Validate risk management checks."""

        # Position size check
        if 'position_size' in risk_checks:
            max_position = settings.max_position_size
            if risk_checks['position_size'] > max_position:
                return {
                    'approved': False,
                    'reason': f'Position size {risk_checks["position_size"]} exceeds limit {max_position}'
                }

        # Portfolio risk check
        if 'portfolio_risk' in risk_checks:
            max_risk = settings.max_portfolio_risk
            if risk_checks['portfolio_risk'] > max_risk:
                return {
                    'approved': False,
                    'reason': f'Portfolio risk {risk_checks["portfolio_risk"]} exceeds limit {max_risk}'
                }

        # Liquidity check
        if 'liquidity' in risk_checks:
            if not risk_checks['liquidity']:
                return {
                    'approved': False,
                    'reason': 'Insufficient liquidity for trade'
                }

        return {'approved': True, 'reason': 'All checks passed'}

    async def get_portfolio_summary(self) -> Dict[str, Any]:
        """Get comprehensive portfolio summary."""

        try:
            account_info = await self.client.get_account_info()
            positions = await self.client.get_positions()

            total_value = account_info.get('portfolio_value', 0)
            cash_balance = account_info.get('cash', 0)
            positions_value = sum(pos.get('market_value', 0) for pos in positions)

            return {
                'account': account_info,
                'positions': positions,
                'summary': {
                    'total_value': total_value,
                    'cash_balance': cash_balance,
                    'positions_value': positions_value,
                    'positions_count': len(positions),
                    'timestamp': datetime.now().isoformat()
                }
            }

        except Exception as e:
            logger.error(f"Error getting portfolio summary: {e}")
            return {}

    async def get_order_history(self, status: str = 'all', limit: int = 100) -> List[Dict[str, Any]]:
        """Get order history - delegate to client."""
        return await self.client.get_order_history(status, limit)

    def clear_order_cache(self):
        """Clear the order cache."""
        self._order_cache.clear()
        logger.info("Order cache cleared")


# Global Alpaca trading manager instance
alpaca_client = AlpacaTradingManager()

# Force reload timestamp: 2025-09-21 13:01
