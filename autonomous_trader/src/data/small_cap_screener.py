"""Small-cap stock screening system for trading opportunities."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import random
import string

from config.settings import settings
from data.data_manager import data_manager
from data.providers.alpha_vantage import alpha_vantage
from data.storage.repository import SmallCapRepository

logger = logging.getLogger(__name__)


class SmallCapScreener:
    """Screen and filter small-cap stocks (~$300M market cap)."""

    def __init__(self):
        self.data_manager = data_manager
        self.alpha_vantage = alpha_vantage
        self.repository = None  # Will be set when database is available

        # Screening criteria
        self.min_market_cap = settings.min_market_cap
        self.max_market_cap = settings.max_market_cap
        self.min_daily_volume = settings.min_daily_volume
        self.min_dollar_volume = settings.min_dollar_volume

        # Fundamental criteria
        self.fundamental_criteria = {
            'revenue_growth': 10,      # Min 10% revenue growth
            'roe': 15,                 # Min 15% ROE
            'current_ratio': 1.5,      # Min 1.5 current ratio
            'debt_to_equity': 0.5,     # Max 0.5 debt/equity
            'insider_ownership': 10    # Min 10% insider ownership
        }

    async def initialize(self, session):
        """Initialize screener with database session."""
        from data.storage.repository import SmallCapRepository
        self.repository = SmallCapRepository(session)

    async def screen_universe(self, max_candidates: int = 50) -> List[Dict[str, Any]]:
        """Screen for tradeable small-cap opportunities."""

        try:
            logger.info("Starting small-cap universe screening")

            # 1. Initial market cap filter
            candidates = await self._filter_by_market_cap()

            logger.info(f"Market cap filter: {len(candidates)} candidates")

            # 2. Liquidity filter
            liquid_candidates = await self._filter_by_liquidity(candidates)

            logger.info(f"Liquidity filter: {len(liquid_candidates)} candidates")

            # 3. Fundamental quality screen
            quality_candidates = await self._quality_screen(liquid_candidates)

            logger.info(f"Quality filter: {len(quality_candidates)} candidates")

            # 4. Technical screening
            technical_candidates = await self._technical_screen(quality_candidates)

            logger.info(f"Technical filter: {len(technical_candidates)} candidates")

            # 5. Final scoring and ranking
            scored_candidates = await self._score_candidates(technical_candidates)

            # Limit to max candidates
            final_candidates = scored_candidates[:max_candidates]

            # Update database
            await self._update_universe_data(final_candidates)

            logger.info(f"Screening completed: {len(final_candidates)} final candidates")
            return final_candidates

        except Exception as e:
            logger.error(f"Error in screening universe: {e}")
            return []

    async def _filter_by_market_cap(self) -> List[Dict[str, Any]]:
        """Filter stocks by market cap range."""

        try:
            # Get symbols in market cap range from Alpha Vantage
            # Since Alpha Vantage doesn't provide bulk market cap data,
            # we'll use a list of known small-cap symbols or get them from other sources

            # For now, use a sample of small-cap symbols
            # In production, you'd get this from a more comprehensive data source
            sample_symbols = self._get_sample_small_cap_symbols()

            candidates = []

            for symbol in sample_symbols:
                try:
                    # Get market data
                    quote = await self.data_manager.get_comprehensive_market_data(symbol)

                    if quote and quote.get('quote'):
                        market_cap = quote['quote'].get('market_cap')

                        if market_cap and self.min_market_cap <= market_cap <= self.max_market_cap:
                            candidates.append({
                                'symbol': symbol,
                                'market_cap': market_cap,
                                'quote': quote['quote']
                            })

                except Exception as e:
                    logger.warning(f"Error checking market cap for {symbol}: {e}")
                    continue

            return candidates

        except Exception as e:
            logger.error(f"Error filtering by market cap: {e}")
            return []

    def _get_sample_small_cap_symbols(self) -> List[str]:
        """Get sample small-cap symbols for testing."""

        # This is a placeholder - in production, you'd have a comprehensive list
        # or get them from a data provider
        sample_symbols = [
            'PLTR', 'UPST', 'SOFI', 'HOOD', 'RIVN', 'LCID', 'FUBO', 'OPEN',
            'WISH', 'CLOV', 'WKHS', 'PSFE', 'BBIG', 'CEI', 'AMC', 'GME',
            'BB', 'NOK', 'EXPR', 'KOSS', 'NNDM', 'SENS', 'ZOM', 'ONTX'
        ]

        # Add some randomly generated symbols for variety
        for _ in range(50):
            symbol = ''.join(random.choices(string.ascii_uppercase, k=4))
            sample_symbols.append(symbol)

        return sample_symbols[:100]  # Limit to 100 for testing

    async def _filter_by_liquidity(
        self,
        candidates: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        """Apply liquidity filters."""

        try:
            liquid_candidates = []

            for candidate in candidates:
                try:
                    symbol = candidate['symbol']
                    quote = candidate.get('quote', {})

                    volume = quote.get('volume', 0)
                    price = quote.get('price', 0)

                    if price > 0:
                        dollar_volume = volume * price
                    else:
                        dollar_volume = 0

                    # Check liquidity criteria
                    if (volume >= self.min_daily_volume and
                        dollar_volume >= self.min_dollar_volume):

                        candidate['volume'] = volume
                        candidate['dollar_volume'] = dollar_volume
                        liquid_candidates.append(candidate)

                except Exception as e:
                    logger.warning(f"Error checking liquidity for {candidate['symbol']}: {e}")
                    continue

            return liquid_candidates

        except Exception as e:
            logger.error(f"Error filtering by liquidity: {e}")
            return []

    async def _quality_screen(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply fundamental quality filters."""

        try:
            quality_candidates = []

            for candidate in candidates:
                try:
                    symbol = candidate['symbol']

                    # Get fundamental data
                    fundamentals = await self.data_manager.get_fundamentals(symbol)

                    if not fundamentals:
                        continue

                    # Extract key metrics
                    overview = fundamentals.get('overview', {})

                    revenue_growth = self._extract_revenue_growth(fundamentals)
                    roe = self._extract_roe(overview)
                    current_ratio = self._extract_current_ratio(overview)
                    debt_to_equity = self._extract_debt_to_equity(overview)
                    insider_ownership = self._extract_insider_ownership(overview)

                    # Apply quality criteria
                    if self._meets_quality_criteria({
                        'revenue_growth': revenue_growth,
                        'roe': roe,
                        'current_ratio': current_ratio,
                        'debt_to_equity': debt_to_equity,
                        'insider_ownership': insider_ownership
                    }):
                        candidate['fundamentals'] = {
                            'revenue_growth': revenue_growth,
                            'roe': roe,
                            'current_ratio': current_ratio,
                            'debt_to_equity': debt_to_equity,
                            'insider_ownership': insider_ownership
                        }
                        quality_candidates.append(candidate)

                except Exception as e:
                    logger.warning(f"Error in quality screen for {candidate['symbol']}: {e}")
                    continue

            return quality_candidates

        except Exception as e:
            logger.error(f"Error in quality screen: {e}")
            return []

    def _extract_revenue_growth(self, fundamentals: Dict[str, Any]) -> float:
        """Extract revenue growth rate."""

        try:
            # Look for revenue growth in overview
            overview = fundamentals.get('overview', {})

            # Try different field names
            revenue_growth = (
                overview.get('RevenueGrowth', 0) or
                overview.get('RevenueGrowthTTM', 0) or
                overview.get('QuarterlyRevenueGrowthYOY', 0) or
                0
            )

            return float(revenue_growth)

        except (ValueError, TypeError):
            return 0

    def _extract_roe(self, overview: Dict[str, Any]) -> float:
        """Extract Return on Equity."""

        try:
            return float(overview.get('ReturnOnEquity', 0))
        except (ValueError, TypeError):
            return 0

    def _extract_current_ratio(self, overview: Dict[str, Any]) -> float:
        """Extract current ratio."""

        try:
            return float(overview.get('CurrentRatio', 0))
        except (ValueError, TypeError):
            return 0

    def _extract_debt_to_equity(self, overview: Dict[str, Any]) -> float:
        """Extract debt to equity ratio."""

        try:
            debt_to_equity = overview.get('DebtToEquity', 0)
            return float(debt_to_equity) if debt_to_equity else 0
        except (ValueError, TypeError):
            return 0

    def _extract_insider_ownership(self, overview: Dict[str, Any]) -> float:
        """Extract insider ownership percentage."""

        try:
            # This data might not be available in Alpha Vantage
            # Return a placeholder value
            return 15  # Placeholder
        except Exception:
            return 0

    def _meets_quality_criteria(self, metrics: Dict[str, float]) -> bool:
        """Check if metrics meet quality criteria."""

        return (
            metrics.get('revenue_growth', 0) >= self.fundamental_criteria['revenue_growth'] and
            metrics.get('roe', 0) >= self.fundamental_criteria['roe'] and
            metrics.get('current_ratio', 0) >= self.fundamental_criteria['current_ratio'] and
            metrics.get('debt_to_equity', 0) <= self.fundamental_criteria['debt_to_equity'] and
            metrics.get('insider_ownership', 0) >= self.fundamental_criteria['insider_ownership']
        )

    async def _technical_screen(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Apply technical analysis filters."""

        try:
            technical_candidates = []

            for candidate in candidates:
                try:
                    symbol = candidate['symbol']

                    # Get technical indicators
                    technicals = await self.data_manager.get_technical_indicators(symbol)

                    if not technicals:
                        continue

                    # Extract key technical metrics
                    rsi = self._extract_rsi(technicals)
                    macd_signal = self._extract_macd_signal(technicals)
                    price_vs_ma50 = self._extract_price_vs_ma50(candidate)
                    volume_ratio = self._extract_volume_ratio(candidate)

                    # Apply technical criteria
                    if self._meets_technical_criteria({
                        'rsi': rsi,
                        'macd_signal': macd_signal,
                        'price_vs_ma50': price_vs_ma50,
                        'volume_ratio': volume_ratio
                    }):
                        candidate['technicals'] = {
                            'rsi': rsi,
                            'macd_signal': macd_signal,
                            'price_vs_ma50': price_vs_ma50,
                            'volume_ratio': volume_ratio
                        }
                        technical_candidates.append(candidate)

                except Exception as e:
                    logger.warning(f"Error in technical screen for {candidate['symbol']}: {e}")
                    continue

            return technical_candidates

        except Exception as e:
            logger.error(f"Error in technical screen: {e}")
            return []

    def _extract_rsi(self, technicals: Dict[str, Any]) -> float:
        """Extract RSI value."""

        try:
            rsi_data = technicals.get('RSI', {}).get('Technical Analysis: RSI', {})
            if rsi_data:
                latest_date = max(rsi_data.keys())
                return float(rsi_data[latest_date].get('RSI', 50))
            return 50
        except (ValueError, TypeError, KeyError):
            return 50

    def _extract_macd_signal(self, technicals: Dict[str, Any]) -> str:
        """Extract MACD signal."""

        try:
            macd_data = technicals.get('MACD', {}).get('Technical Analysis: MACD', {})
            if macd_data:
                latest_date = max(macd_data.keys())
                macd = float(macd_data[latest_date].get('MACD', 0))
                signal = float(macd_data[latest_date].get('MACD_Signal', 0))

                return 'BULLISH' if macd > signal else 'BEARISH'
            return 'NEUTRAL'
        except (ValueError, TypeError, KeyError):
            return 'NEUTRAL'

    def _extract_price_vs_ma50(self, candidate: Dict[str, Any]) -> float:
        """Extract price vs 50-day MA ratio."""

        try:
            # This would need historical data to calculate properly
            # For now, return neutral value
            return 1.0
        except Exception:
            return 1.0

    def _extract_volume_ratio(self, candidate: Dict[str, Any]) -> float:
        """Extract volume ratio."""

        try:
            return candidate.get('volume_ratio', 1.0)
        except Exception:
            return 1.0

    def _meets_technical_criteria(self, metrics: Dict[str, Any]) -> bool:
        """Check if technical metrics meet criteria."""

        # Simplified technical criteria
        rsi = metrics.get('rsi', 50)
        macd_signal = metrics.get('macd_signal', 'NEUTRAL')
        price_vs_ma50 = metrics.get('price_vs_ma50', 1.0)
        volume_ratio = metrics.get('volume_ratio', 1.0)

        return (
            30 <= rsi <= 70 and  # Not overbought/oversold
            macd_signal == 'BULLISH' and  # Bullish momentum
            price_vs_ma50 >= 0.95 and  # Not too far below MA
            volume_ratio >= 1.2  # Above average volume
        )

    async def _score_candidates(self, candidates: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Score and rank candidates."""

        try:
            scored_candidates = []

            for candidate in candidates:
                try:
                    score = self._calculate_screening_score(candidate)

                    candidate['screening_score'] = score
                    candidate['scoring_factors'] = self._get_scoring_factors(candidate)

                    scored_candidates.append(candidate)

                except Exception as e:
                    logger.warning(f"Error scoring candidate {candidate['symbol']}: {e}")
                    continue

            # Sort by score (highest first)
            scored_candidates.sort(key=lambda x: x['screening_score'], reverse=True)

            return scored_candidates

        except Exception as e:
            logger.error(f"Error scoring candidates: {e}")
            return []

    def _calculate_screening_score(self, candidate: Dict[str, Any]) -> float:
        """Calculate screening score for a candidate."""

        try:
            score = 50  # Base score

            # Market cap scoring (prefer mid-small caps over micro caps)
            market_cap = candidate.get('market_cap', 0)
            if market_cap > 500_000_000:  # $500M+
                score += 10
            elif market_cap > 300_000_000:  # $300M+
                score += 5

            # Volume scoring
            volume = candidate.get('volume', 0)
            if volume > 1_000_000:
                score += 15
            elif volume > 500_000:
                score += 10

            # Dollar volume scoring
            dollar_volume = candidate.get('dollar_volume', 0)
            if dollar_volume > 5_000_000:
                score += 15
            elif dollar_volume > 2_000_000:
                score += 10

            # Fundamental scoring
            fundamentals = candidate.get('fundamentals', {})
            revenue_growth = fundamentals.get('revenue_growth', 0)
            if revenue_growth > 20:
                score += 15
            elif revenue_growth > 15:
                score += 10
            elif revenue_growth > 10:
                score += 5

            roe = fundamentals.get('roe', 0)
            if roe > 20:
                score += 15
            elif roe > 15:
                score += 10
            elif roe > 10:
                score += 5

            # Technical scoring
            technicals = candidate.get('technicals', {})
            rsi = technicals.get('rsi', 50)
            if 35 <= rsi <= 65:
                score += 10

            macd_signal = technicals.get('macd_signal', 'NEUTRAL')
            if macd_signal == 'BULLISH':
                score += 10

            volume_ratio = technicals.get('volume_ratio', 1.0)
            if volume_ratio > 1.5:
                score += 10
            elif volume_ratio > 1.2:
                score += 5

            return min(score, 100)  # Cap at 100

        except Exception as e:
            logger.error(f"Error calculating score: {e}")
            return 50

    def _get_scoring_factors(self, candidate: Dict[str, Any]) -> Dict[str, Any]:
        """Get scoring factors for transparency."""

        return {
            'market_cap_score': 10 if candidate.get('market_cap', 0) > 500_000_000 else 5,
            'volume_score': 15 if candidate.get('volume', 0) > 1_000_000 else 10,
            'fundamental_score': 20 if candidate.get('fundamentals', {}).get('revenue_growth', 0) > 20 else 10,
            'technical_score': 15 if candidate.get('technicals', {}).get('macd_signal') == 'BULLISH' else 5,
            'total_score': candidate.get('screening_score', 50)
        }

    async def _update_universe_data(self, candidates: List[Dict[str, Any]]):
        """Update the small-cap universe database."""

        try:
            if not self.repository:
                return

            for candidate in candidates:
                try:
                    await self.repository.upsert_stock({
                        'symbol': candidate['symbol'],
                        'company_name': candidate.get('company_name', ''),
                        'market_cap': candidate.get('market_cap', 0),
                        'daily_volume': candidate.get('volume', 0),
                        'sector': candidate.get('sector', ''),
                        'screening_score': candidate.get('screening_score', 0),
                        'is_tradeable': True,
                        'fundamentals': candidate.get('fundamentals', {}),
                        'technicals': candidate.get('technicals', {})
                    })

                except Exception as e:
                    logger.warning(f"Error updating universe data for {candidate['symbol']}: {e}")

        except Exception as e:
            logger.error(f"Error updating universe data: {e}")

    async def get_top_candidates(self, limit: int = 20) -> List[Dict[str, Any]]:
        """Get top screening candidates."""

        try:
            if self.repository:
                return await self.repository.get_tradeable_universe(
                    min_score=60,  # Only high-quality candidates
                    limit=limit
                )
            else:
                # Fallback to recent screening results
                return []

        except Exception as e:
            logger.error(f"Error getting top candidates: {e}")
            return []

    async def refresh_screening(self):
        """Refresh the screening process."""

        try:
            logger.info("Starting screening refresh")

            # Run full screening
            candidates = await self.screen_universe(max_candidates=100)

            # Update state manager
            from core.state_manager import state_manager
            await state_manager.update_state(
                last_screening_run=datetime.now(),
                screening_candidates=[c['symbol'] for c in candidates[:20]]
            )

            logger.info(f"Screening refresh completed: {len(candidates)} candidates")

            return len(candidates)

        except Exception as e:
            logger.error(f"Error refreshing screening: {e}")
            return 0


# Global small-cap screener instance
small_cap_screener = SmallCapScreener()
