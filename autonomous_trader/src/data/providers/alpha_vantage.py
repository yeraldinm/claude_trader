"""Alpha Vantage data provider for market data and fundamentals."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import time
import requests
import pandas as pd
import numpy as np
from decimal import Decimal

from config.settings import settings

logger = logging.getLogger(__name__)


class AlphaVantageClient:
    """Client for Alpha Vantage API."""

    def __init__(self):
        self.api_key = settings.alpha_vantage_api_key
        self.base_url = "https://www.alphavantage.co/query"
        self.session = requests.Session()
        self._rate_limit_delay = 0.25  # 250ms between requests
        self._last_request_time = 0

    def _rate_limit_wait(self):
        """Implement rate limiting."""
        current_time = time.time()
        time_since_last = current_time - self._last_request_time

        if time_since_last < self._rate_limit_delay:
            sleep_time = self._rate_limit_delay - time_since_last
            time.sleep(sleep_time)

        self._last_request_time = time.time()

    def _make_request(self, function: str, **params) -> Dict[str, Any]:
        """Make API request with error handling."""
        self._rate_limit_wait()

        params['apikey'] = self.api_key
        params['function'] = function

        try:
            response = self.session.get(self.base_url, params=params, timeout=30)
            response.raise_for_status()

            data = response.json()

            # Check for API errors
            if 'Error Message' in data:
                raise ValueError(f"Alpha Vantage API error: {data['Error Message']}")

            if 'Note' in data:
                raise ValueError(f"Alpha Vantage API rate limit: {data['Note']}")

            return data

        except requests.exceptions.RequestException as e:
            logger.error(f"Alpha Vantage request failed: {e}")
            raise
        except ValueError as e:
            logger.error(f"Alpha Vantage API error: {e}")
            raise

    async def get_real_time_quote(self, symbol: str) -> Dict[str, Any]:
        """Get real-time quote for a symbol."""
        try:
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("GLOBAL_QUOTE", symbol=symbol)
            )

            quote_data = data.get('Global Quote', {})

            if not quote_data:
                return {}

            return {
                'symbol': symbol,
                'price': Decimal(str(quote_data.get('05. price', '0'))),
                'volume': int(quote_data.get('06. volume', '0')),
                'high': Decimal(str(quote_data.get('03. high', '0'))),
                'low': Decimal(str(quote_data.get('04. low', '0'))),
                'change': Decimal(str(quote_data.get('09. change', '0'))),
                'change_percent': quote_data.get('10. change percent', '0%'),
                'timestamp': datetime.now()
            }

        except Exception as e:
            logger.error(f"Error getting quote for {symbol}: {e}")
            return {}

    async def get_daily_prices(
        self,
        symbol: str,
        output_size: str = "compact"  # compact = 100 days, full = 20+ years
    ) -> List[Dict[str, Any]]:
        """Get daily price history for a symbol."""
        try:
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("TIME_SERIES_DAILY", symbol=symbol, outputsize=output_size)
            )

            time_series = data.get('Time Series (Daily)', {})
            prices = []

            for date_str, daily_data in time_series.items():
                try:
                    prices.append({
                        'symbol': symbol,
                        'date': date_str,
                        'timestamp': datetime.strptime(date_str, '%Y-%m-%d'),
                        'open': Decimal(str(daily_data.get('1. open', '0'))),
                        'high': Decimal(str(daily_data.get('2. high', '0'))),
                        'low': Decimal(str(daily_data.get('3. low', '0'))),
                        'close': Decimal(str(daily_data.get('4. close', '0'))),
                        'volume': int(daily_data.get('5. volume', '0')),
                        'adjusted_close': Decimal(str(daily_data.get('5. adjusted close', '0')))
                    })
                except (ValueError, KeyError) as e:
                    logger.warning(f"Error parsing daily data for {symbol} on {date_str}: {e}")
                    continue

            return sorted(prices, key=lambda x: x['timestamp'])

        except Exception as e:
            logger.error(f"Error getting daily prices for {symbol}: {e}")
            return []

    async def get_intraday_prices(
        self,
        symbol: str,
        interval: str = "5min",  # 1min, 5min, 15min, 30min, 60min
        output_size: str = "compact"
    ) -> List[Dict[str, Any]]:
        """Get intraday price data."""
        try:
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request(
                    "TIME_SERIES_INTRADAY",
                    symbol=symbol,
                    interval=interval,
                    outputsize=output_size
                )
            )

            time_series = data.get(f'Time Series ({interval})', {})
            prices = []

            for timestamp_str, price_data in time_series.items():
                try:
                    prices.append({
                        'symbol': symbol,
                        'timestamp': datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S'),
                        'open': Decimal(str(price_data.get('1. open', '0'))),
                        'high': Decimal(str(price_data.get('2. high', '0'))),
                        'low': Decimal(str(price_data.get('3. low', '0'))),
                        'close': Decimal(str(price_data.get('4. close', '0'))),
                        'volume': int(price_data.get('5. volume', '0'))
                    })
                except (ValueError, KeyError) as e:
                    logger.warning(f"Error parsing intraday data for {symbol}: {e}")
                    continue

            return sorted(prices, key=lambda x: x['timestamp'])

        except Exception as e:
            logger.error(f"Error getting intraday prices for {symbol}: {e}")
            return []

    async def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """Get fundamental data for a company."""
        try:
            # Get company overview
            overview = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("OVERVIEW", symbol=symbol)
            )

            # Get income statement
            income = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("INCOME_STATEMENT", symbol=symbol)
            )

            # Get balance sheet
            balance = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("BALANCE_SHEET", symbol=symbol)
            )

            # Get cash flow
            cash_flow = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("CASH_FLOW", symbol=symbol)
            )

            return {
                'symbol': symbol,
                'overview': overview,
                'income_statement': income.get('annualReports', []) if income else [],
                'balance_sheet': balance.get('annualReports', []) if balance else [],
                'cash_flow': cash_flow.get('annualReports', []) if cash_flow else []
            }

        except Exception as e:
            logger.error(f"Error getting fundamentals for {symbol}: {e}")
            return {'symbol': symbol, 'error': str(e)}

    async def get_technical_indicators(
        self,
        symbol: str,
        indicators: List[str] = None
    ) -> Dict[str, Any]:
        """Get technical indicators."""
        if indicators is None:
            indicators = ['SMA', 'EMA', 'RSI', 'MACD', 'BBANDS']

        try:
            results = {}

            # Get Simple Moving Averages
            if 'SMA' in indicators:
                sma_data = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self._make_request("SMA", symbol=symbol, interval="daily", time_period=20, series_type="close")
                )
                results['SMA'] = sma_data

            # Get RSI
            if 'RSI' in indicators:
                rsi_data = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self._make_request("RSI", symbol=symbol, interval="daily", time_period=14, series_type="close")
                )
                results['RSI'] = rsi_data

            # Get MACD
            if 'MACD' in indicators:
                macd_data = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self._make_request("MACD", symbol=symbol, interval="daily", series_type="close")
                )
                results['MACD'] = macd_data

            # Get Bollinger Bands
            if 'BBANDS' in indicators:
                bbands_data = await asyncio.get_event_loop().run_in_executor(
                    None,
                    lambda: self._make_request("BBANDS", symbol=symbol, interval="daily", time_period=20, series_type="close")
                )
                results['BBANDS'] = bbands_data

            return results

        except Exception as e:
            logger.error(f"Error getting technical indicators for {symbol}: {e}")
            return {}

    async def get_sector_performance(self) -> Dict[str, Any]:
        """Get sector performance data."""
        try:
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("SECTOR")
            )

            return data.get('Rank A: Real-Time Performance', {})

        except Exception as e:
            logger.error(f"Error getting sector performance: {e}")
            return {}

    async def search_symbols(self, keywords: str) -> List[Dict[str, Any]]:
        """Search for symbols by keywords."""
        try:
            data = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self._make_request("SYMBOL_SEARCH", keywords=keywords)
            )

            matches = data.get('bestMatches', [])
            results = []

            for match in matches:
                results.append({
                    'symbol': match.get('1. symbol', ''),
                    'name': match.get('2. name', ''),
                    'type': match.get('3. type', ''),
                    'region': match.get('4. region', ''),
                    'market_open': match.get('5. marketOpen', ''),
                    'market_close': match.get('6. marketClose', ''),
                    'timezone': match.get('7. timezone', ''),
                    'currency': match.get('8. currency', ''),
                    'match_score': match.get('9. matchScore', '0')
                })

            return results

        except Exception as e:
            logger.error(f"Error searching symbols for {keywords}: {e}")
            return []


class AlphaVantageManager:
    """Manager for Alpha Vantage client with caching and optimization."""

    def __init__(self):
        self.client = AlphaVantageClient()
        self._price_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timeout = 300  # 5 minutes cache

    async def get_enhanced_quote(self, symbol: str) -> Dict[str, Any]:
        """Get enhanced quote with additional metrics."""
        try:
            # Get real-time quote
            quote = await self.client.get_real_time_quote(symbol)

            if not quote:
                return {}

            # Add calculated metrics
            quote.update({
                'market_cap': await self._calculate_market_cap(symbol, quote.get('price', 0)),
                'volume_ratio': await self._calculate_volume_ratio(symbol),
                'price_vs_ma50': await self._calculate_price_vs_ma(symbol),
                'sector_performance': await self.client.get_sector_performance()
            })

            return quote

        except Exception as e:
            logger.error(f"Error getting enhanced quote for {symbol}: {e}")
            return {}

    async def _calculate_market_cap(self, symbol: str, price: Decimal) -> Optional[int]:
        """Calculate market cap (placeholder - would need shares outstanding)."""
        # This is a placeholder - in reality you'd need shares outstanding data
        return None

    async def _calculate_volume_ratio(self, symbol: str) -> float:
        """Calculate volume ratio vs 30-day average."""
        try:
            # Get recent daily prices
            prices = await self.client.get_daily_prices(symbol, output_size="compact")

            if len(prices) < 30:
                return 1.0

            recent_volumes = [p['volume'] for p in prices[-5:]]  # Last 5 days
            avg_volume_30d = sum([p['volume'] for p in prices[-30:]]) / 30

            recent_avg = sum(recent_volumes) / len(recent_volumes)

            return recent_avg / avg_volume_30d if avg_volume_30d > 0 else 1.0

        except Exception:
            return 1.0

    async def _calculate_price_vs_ma(self, symbol: str) -> Optional[float]:
        """Calculate price vs 50-day moving average."""
        try:
            prices = await self.client.get_daily_prices(symbol, output_size="compact")

            if len(prices) < 50:
                return None

            # Calculate 50-day moving average
            closes = [float(p['close']) for p in prices[-50:]]
            ma_50 = sum(closes) / len(closes)
            current_price = float(prices[-1]['close'])

            return (current_price - ma_50) / ma_50  # Return as percentage

        except Exception:
            return None

    async def get_batch_quotes(self, symbols: List[str], max_concurrent: int = 5) -> Dict[str, Any]:
        """Get quotes for multiple symbols with rate limiting."""
        results = {}

        # Process symbols in batches to respect rate limits
        for i in range(0, len(symbols), max_concurrent):
            batch = symbols[i:i + max_concurrent]

            tasks = [self.client.get_real_time_quote(symbol) for symbol in batch]
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)

            for symbol, result in zip(batch, batch_results):
                if isinstance(result, Exception):
                    logger.error(f"Error getting quote for {symbol}: {result}")
                    results[symbol] = {}
                else:
                    results[symbol] = result

            # Rate limiting delay between batches
            if i + max_concurrent < len(symbols):
                await asyncio.sleep(1)

        return results

    def clear_cache(self):
        """Clear the price cache."""
        self._price_cache.clear()
        logger.info("Alpha Vantage cache cleared")


# Global Alpha Vantage manager instance
alpha_vantage = AlphaVantageManager()
