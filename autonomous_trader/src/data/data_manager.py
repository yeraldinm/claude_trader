"""Data manager for coordinating multiple data providers."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import redis
import json

from config.settings import settings
from .providers.alpha_vantage import alpha_vantage
from .providers.sec_api import sec_client
from .storage.repository import MarketDataRepository

logger = logging.getLogger(__name__)


class DataManager:
    """Coordinates data retrieval from multiple providers."""

    def __init__(self):
        self.alpha_vantage = alpha_vantage
        self.sec_client = sec_client
        self.redis_client = redis.Redis.from_url(settings.redis_url, decode_responses=True)
        self.market_repo = None  # Will be set when database is available

    async def initialize(self, session):
        """Initialize data manager with database session."""
        from .storage.repository import MarketDataRepository
        self.market_repo = MarketDataRepository(session)

    async def get_comprehensive_market_data(
        self,
        symbol: str,
        include_fundamentals: bool = True,
        include_technicals: bool = True,
        include_filings: bool = False
    ) -> Dict[str, Any]:
        """Get comprehensive market data for a symbol."""

        try:
            # Get real-time quote
            quote = await self.alpha_vantage.get_enhanced_quote(symbol)

            if not quote:
                logger.warning(f"No quote data available for {symbol}")
                return {}

            # Get historical data
            historical_data = await self.get_historical_data(symbol)

            # Get fundamentals if requested
            fundamentals = {}
            if include_fundamentals:
                fundamentals = await self.get_fundamentals(symbol)

            # Get technical indicators if requested
            technicals = {}
            if include_technicals:
                technicals = await self.get_technical_indicators(symbol)

            # Get recent SEC filings if requested
            filings = []
            if include_filings:
                filings = await self.get_recent_filings(symbol)

            return {
                'symbol': symbol,
                'quote': quote,
                'historical': historical_data,
                'fundamentals': fundamentals,
                'technicals': technicals,
                'filings': filings,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting comprehensive data for {symbol}: {e}")
            return {}

    async def get_historical_data(
        self,
        symbol: str,
        days: int = 90
    ) -> List[Dict[str, Any]]:
        """Get historical price data."""

        try:
            # Check cache first
            cache_key = f"historical:{symbol}:{days}"
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                return json.loads(cached_data)

            # Get from Alpha Vantage
            historical_data = await self.alpha_vantage.client.get_daily_prices(
                symbol,
                output_size="compact" if days <= 100 else "full"
            )

            # Cache the data (expire in 1 hour)
            self.redis_client.setex(
                cache_key,
                3600,
                json.dumps(historical_data)
            )

            return historical_data

        except Exception as e:
            logger.error(f"Error getting historical data for {symbol}: {e}")
            return []

    async def get_fundamentals(self, symbol: str) -> Dict[str, Any]:
        """Get fundamental data for a symbol."""

        try:
            # Check cache first
            cache_key = f"fundamentals:{symbol}"
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                return json.loads(cached_data)

            # Get from Alpha Vantage
            fundamentals = await self.alpha_vantage.client.get_fundamentals(symbol)

            # Cache the data (expire in 6 hours)
            self.redis_client.setex(
                cache_key,
                21600,
                json.dumps(fundamentals)
            )

            return fundamentals

        except Exception as e:
            logger.error(f"Error getting fundamentals for {symbol}: {e}")
            return {}

    async def get_technical_indicators(self, symbol: str) -> Dict[str, Any]:
        """Get technical indicators for a symbol."""

        try:
            # Check cache first
            cache_key = f"technicals:{symbol}"
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                return json.loads(cached_data)

            # Get from Alpha Vantage
            technicals = await self.alpha_vantage.client.get_technical_indicators(symbol)

            # Cache the data (expire in 1 hour)
            self.redis_client.setex(
                cache_key,
                3600,
                json.dumps(technicals)
            )

            return technicals

        except Exception as e:
            logger.error(f"Error getting technicals for {symbol}: {e}")
            return {}

    async def get_recent_filings(self, symbol: str) -> List[Dict[str, Any]]:
        """Get recent SEC filings for a symbol."""

        try:
            # Check cache first
            cache_key = f"filings:{symbol}"
            cached_data = self.redis_client.get(cache_key)

            if cached_data:
                return json.loads(cached_data)

            # Get from SEC API
            filings = await self.sec_client.get_recent_filings(symbol)

            # Cache the data (expire in 2 hours)
            self.redis_client.setex(
                cache_key,
                7200,
                json.dumps(filings)
            )

            return filings

        except Exception as e:
            logger.error(f"Error getting filings for {symbol}: {e}")
            return []

    async def get_batch_market_data(
        self,
        symbols: List[str],
        max_concurrent: int = 10
    ) -> Dict[str, Any]:
        """Get market data for multiple symbols."""

        try:
            # Split symbols into batches
            results = {}

            for i in range(0, len(symbols), max_concurrent):
                batch = symbols[i:i + max_concurrent]

                # Get quotes for batch
                batch_quotes = await self.alpha_vantage.get_batch_quotes(batch)

                for symbol, quote in batch_quotes.items():
                    if quote:  # Only process if we got data
                        results[symbol] = {
                            'quote': quote,
                            'timestamp': datetime.now().isoformat()
                        }

                # Rate limiting delay
                if i + max_concurrent < len(symbols):
                    await asyncio.sleep(1)

            return results

        except Exception as e:
            logger.error(f"Error getting batch market data: {e}")
            return {}

    async def update_market_data_cache(self, symbols: List[str]) -> int:
        """Update market data cache for a list of symbols."""

        try:
            updated_count = 0

            for symbol in symbols:
                try:
                    # Get comprehensive data
                    data = await self.get_comprehensive_market_data(
                        symbol,
                        include_fundamentals=False,  # Skip fundamentals for speed
                        include_filings=False       # Skip filings for speed
                    )

                    if data:
                        updated_count += 1
                        logger.debug(f"Updated cache for {symbol}")

                except Exception as e:
                    logger.error(f"Error updating cache for {symbol}: {e}")
                    continue

            logger.info(f"Updated market data cache for {updated_count}/{len(symbols)} symbols")
            return updated_count

        except Exception as e:
            logger.error(f"Error in batch cache update: {e}")
            return 0

    async def get_market_sentiment(self) -> Dict[str, Any]:
        """Get overall market sentiment indicators."""

        try:
            # Get sector performance
            sector_performance = await self.alpha_vantage.client.get_sector_performance()

            # Get VIX data (placeholder - would need VIX API)
            vix_data = {}

            # Get market breadth indicators (placeholder)
            breadth_data = {}

            return {
                'sector_performance': sector_performance,
                'vix': vix_data,
                'market_breadth': breadth_data,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error getting market sentiment: {e}")
            return {}

    async def analyze_correlation(
        self,
        symbols: List[str],
        days: int = 60
    ) -> Dict[str, Any]:
        """Analyze correlation between symbols."""

        try:
            # Get historical data for all symbols
            historical_data = {}
            for symbol in symbols:
                data = await self.get_historical_data(symbol, days)
                if data:
                    historical_data[symbol] = [
                        float(item['close']) for item in data[-days:]
                    ]

            if len(historical_data) < 2:
                return {}

            # Calculate correlation matrix
            import numpy as np
            import pandas as pd

            df = pd.DataFrame(historical_data)
            correlation_matrix = df.corr()

            return {
                'correlation_matrix': correlation_matrix.to_dict(),
                'symbols': symbols,
                'timestamp': datetime.now().isoformat()
            }

        except Exception as e:
            logger.error(f"Error calculating correlation: {e}")
            return {}

    def clear_cache(self, pattern: str = "*"):
        """Clear data cache."""

        try:
            keys = self.redis_client.keys(f"*{pattern}*")
            if keys:
                self.redis_client.delete(*keys)
                logger.info(f"Cleared {len(keys)} cache entries matching pattern: {pattern}")
            else:
                logger.info(f"No cache entries found matching pattern: {pattern}")

        except Exception as e:
            logger.error(f"Error clearing cache: {e}")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""

        try:
            keys = self.redis_client.keys("*")
            key_patterns = {}

            for key in keys:
                pattern = ":".join(key.split(":")[:-1])
                key_patterns[pattern] = key_patterns.get(pattern, 0) + 1

            return {
                'total_keys': len(keys),
                'patterns': key_patterns,
                'memory_usage': self.redis_client.info().get('used_memory_human', 'Unknown')
            }

        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {}


# Global data manager instance
data_manager = DataManager()
