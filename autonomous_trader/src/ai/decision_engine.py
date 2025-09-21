"""Multi-agent decision engine for autonomous trading."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from decimal import Decimal
import json

from config.settings import settings
from core.state_manager import state_manager
from .trader_persona import ExpertTraderPersona, FundamentalAnalyst, TechnicalAnalyst, RiskAnalyst

logger = logging.getLogger(__name__)


class MultiAgentDecisionEngine:
    """Combines multiple AI agents for comprehensive trading decisions."""

    def __init__(self):
        self.expert_trader = ExpertTraderPersona()
        self.fundamental_analyst = FundamentalAnalyst()
        self.technical_analyst = TechnicalAnalyst()
        self.risk_analyst = RiskAnalyst()

        # Consensus thresholds
        self.min_consensus_score = 70  # Minimum score for consensus
        self.min_confidence_threshold = 60  # Minimum confidence for trade

    async def make_trading_decision(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate consensus trading decision from multiple agents."""

        logger.info(f"Starting multi-agent analysis for {symbol}")

        try:
            # Gather analyses from all agents in parallel
            tasks = [
                self.expert_trader.analyze_trading_decision(symbol, market_data, portfolio_context),
                self.fundamental_analyst.analyze_fundamentals(symbol, market_data.get('fundamentals', {})),
                self.technical_analyst.analyze_technicals(symbol, market_data.get('technicals', {})),
                self.risk_analyst.assess_risks(symbol, market_data, portfolio_context)
            ]

            results = await asyncio.gather(*tasks, return_exceptions=True)

            # Handle any exceptions
            analyses = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    logger.error(f"Agent {i} failed: {result}")
                    analyses.append(self._get_default_analysis())
                else:
                    analyses.append(result)

            # Build consensus decision
            consensus_decision = await self._build_consensus_decision(
                symbol, analyses, market_data, portfolio_context
            )

            # Record the decision
            await state_manager.record_ai_decision({
                'symbol': symbol,
                'decision_type': consensus_decision['decision_type'],
                'confidence': consensus_decision['confidence'],
                'success': None  # Will be updated later
            })

            logger.info(f"Completed multi-agent analysis for {symbol}: {consensus_decision['decision_type']}")
            return consensus_decision

        except Exception as e:
            logger.error(f"Decision engine error for {symbol}: {e}")
            return self._get_fallback_decision(symbol, market_data, portfolio_context)

    async def _build_consensus_decision(
        self,
        symbol: str,
        analyses: List[Dict[str, Any]],
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Build consensus decision from multiple agent analyses."""

        expert_decision = analyses[0]  # Expert trader decision
        fundamental_analysis = analyses[1]
        technical_analysis = analyses[2]
        risk_assessment = analyses[3]

        # Calculate consensus score
        consensus_score = self._calculate_consensus_score(analyses)

        # Determine final decision
        final_decision = await self._determine_final_decision(
            expert_decision,
            fundamental_analysis,
            technical_analysis,
            risk_assessment,
            consensus_score,
            portfolio_context
        )

        # Enhance decision with additional analysis
        enhanced_decision = {
            **final_decision,
            'consensus_score': consensus_score,
            'agent_analyses': {
                'expert_trader': expert_decision,
                'fundamental': fundamental_analysis,
                'technical': technical_analysis,
                'risk': risk_assessment
            },
            'decision_time': datetime.now().isoformat(),
            'symbol': symbol,
            'current_price': market_data.get('price', 0),
            'market_cap': market_data.get('market_cap', 0)
        }

        return enhanced_decision

    def _calculate_consensus_score(self, analyses: List[Dict[str, Any]]) -> float:
        """Calculate consensus score from all agent analyses."""

        scores = []

        # Expert trader confidence
        if 'confidence' in analyses[0]:
            scores.append(analyses[0]['confidence'])

        # Fundamental score
        if 'overall_score' in analyses[1]:
            scores.append(analyses[1]['overall_score'])

        # Technical rating
        if 'technical_rating' in analyses[2]:
            scores.append(analyses[2]['technical_rating'])

        # Risk score (inverse - lower risk is better)
        if 'position_limit' in analyses[3]:
            risk_score = min(analyses[3]['position_limit'] * 2, 100)  # Convert position limit to score
            scores.append(risk_score)

        return sum(scores) / len(scores) if scores else 50

    async def _determine_final_decision(
        self,
        expert_decision: Dict[str, Any],
        fundamental_analysis: Dict[str, Any],
        technical_analysis: Dict[str, Any],
        risk_assessment: Dict[str, Any],
        consensus_score: float,
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Determine final trading decision based on all analyses."""

        # Start with expert trader decision
        final_decision = expert_decision.copy()

        # Adjust based on consensus score
        if consensus_score < self.min_consensus_score:
            final_decision['decision_type'] = 'HOLD'
            final_decision['confidence'] = min(final_decision['confidence'], 40)
            final_decision['position_size'] = 0

        # Risk management overrides
        if risk_assessment.get('risk_level') in ['High', 'Very High']:
            final_decision['position_size'] = min(final_decision['position_size'], 5)
            if final_decision['decision_type'] == 'BUY':
                final_decision['confidence'] = min(final_decision['confidence'], 60)

        # Portfolio constraints
        current_positions = portfolio_context.get('position_count', 0)
        if current_positions >= settings.target_portfolio_size:
            if final_decision['decision_type'] == 'BUY':
                final_decision['decision_type'] = 'HOLD'
                final_decision['position_size'] = 0

        # Check consecutive losses
        consecutive_losses = portfolio_context.get('consecutive_losses', 0)
        if consecutive_losses >= 3:
            if final_decision['decision_type'] == 'BUY':
                final_decision['position_size'] = max(final_decision['position_size'] - 5, 0)

        # Ensure position size limits
        final_decision['position_size'] = min(final_decision['position_size'], settings.max_position_size)

        return final_decision

    def _get_default_analysis(self) -> Dict[str, Any]:
        """Get default analysis when an agent fails."""
        return {
            'decision_type': 'HOLD',
            'confidence': 50,
            'position_size': 0,
            'analysis': 'Agent analysis unavailable'
        }

    def _get_fallback_decision(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Get fallback decision when entire engine fails."""
        return {
            'decision_type': 'HOLD',
            'confidence': 0,
            'position_size': 0,
            'entry_price': market_data.get('price', 0),
            'target_price': market_data.get('price', 0),
            'stop_loss': market_data.get('price', 0),
            'time_horizon': 'N/A',
            'rationale': 'Decision engine failed, defaulting to HOLD for safety',
            'risks': ['Decision engine unavailable'],
            'catalysts': [],
            'technical_setup': 'Analysis unavailable',
            'fundamental_thesis': 'Analysis unavailable',
            'portfolio_fit': 'No change recommended',
            'consensus_score': 0,
            'ai_reasoning': 'FALLBACK_DECISION'
        }


class DecisionEngineManager:
    """Manager for the decision engine with caching and optimization."""

    def __init__(self):
        self.engine = MultiAgentDecisionEngine()
        self._decision_cache: Dict[str, Dict[str, Any]] = {}
        self._cache_timeout = 3600  # 1 hour cache timeout

    async def get_trading_decision(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any],
        use_cache: bool = True
    ) -> Dict[str, Any]:
        """Get trading decision with optional caching."""

        # Check cache first
        if use_cache:
            cache_key = self._get_cache_key(symbol, market_data)
            cached_decision = self._get_cached_decision(cache_key)
            if cached_decision:
                return cached_decision

        # Get fresh decision
        decision = await self.engine.make_trading_decision(
            symbol, market_data, portfolio_context
        )

        # Cache the decision
        if use_cache and decision['confidence'] > 50:
            self._cache_decision(cache_key, decision)

        return decision

    def _get_cache_key(self, symbol: str, market_data: Dict[str, Any]) -> str:
        """Generate cache key for decision."""
        # Create a hash of the key market data to use as cache key
        key_data = {
            'symbol': symbol,
            'price': market_data.get('price'),
            'volume': market_data.get('volume'),
            'rsi': market_data.get('rsi'),
            'timestamp': datetime.now().hour  # Hour-based cache
        }

        key_json = json.dumps(key_data, sort_keys=True)
        return f"decision_{symbol}_{hash(key_json)}"

    def _get_cached_decision(self, cache_key: str) -> Optional[Dict[str, Any]]:
        """Get cached decision if available and not expired."""
        if cache_key in self._decision_cache:
            cached_item = self._decision_cache[cache_key]
            if datetime.now().timestamp() - cached_item['timestamp'] < self._cache_timeout:
                return cached_item['decision']
            else:
                # Remove expired cache entry
                del self._decision_cache[cache_key]

        return None

    def _cache_decision(self, cache_key: str, decision: Dict[str, Any]):
        """Cache a decision."""
        self._decision_cache[cache_key] = {
            'decision': decision,
            'timestamp': datetime.now().timestamp()
        }

    def clear_cache(self):
        """Clear all cached decisions."""
        self._decision_cache.clear()
        logger.info("Decision cache cleared")

    def get_cache_stats(self) -> Dict[str, Any]:
        """Get cache statistics."""
        return {
            'cache_size': len(self._decision_cache),
            'cache_keys': list(self._decision_cache.keys())
        }


# Global decision engine instance
decision_engine = DecisionEngineManager()
