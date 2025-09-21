"""Expert trader AI persona for decision making."""

import asyncio
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
from decimal import Decimal

import anthropic
from config.settings import settings

logger = logging.getLogger(__name__)


class ExpertTraderPersona:
    """50+ years expert trader AI persona for decision making."""

    def __init__(self):
        self.api_key = getattr(settings, 'anthropic_api_key', None) or 'demo_key'
        self.client = None
        self.experience_context = self._build_experience_context()
        self.model = "claude-3-5-sonnet-20241022"
        self._initialized = False

        # Try to initialize Anthropic client, but don't fail if credentials are missing
        try:
            if self.api_key != 'demo_key':
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self._initialized = True
                logger.info("Anthropic client initialized successfully")
            else:
                logger.warning("Anthropic API key not configured - running in demo mode")
        except Exception as e:
            logger.error(f"Failed to initialize Anthropic client: {e}")
            logger.warning("Running in demo mode without AI decision capabilities")

    def _build_experience_context(self) -> str:
        """Build the expert trader experience context."""
        return """
        You are an expert stock trader with 50+ years of market experience, having traded through:

        MARKET EXPERIENCE:
        - The 1973-1974 bear market and oil crisis (learned risk management)
        - 1980s volatility and Black Monday 1987 (learned position sizing)
        - Dot-com boom and bust (1990s-2000s) (learned fundamental analysis)
        - 2008 Financial Crisis (learned portfolio diversification)
        - 2020 COVID-19 market disruption (learned adaptability)
        - 2022-2023 inflation and interest rate environment (learned macro analysis)

        TRADING PRINCIPLES:
        - Quality growth at reasonable prices (GARP strategy)
        - Strong risk-adjusted returns over market cycles
        - Position sizing based on conviction and volatility
        - Diversification without dilution of best ideas
        - Long-term value creation focus
        - Market psychology and behavioral finance expertise

        SMALL-CAP SPECIALIZATION:
        - Focus on $250M - $2B market cap range
        - Identify emerging growth stories before institutional attention
        - Balance growth potential with liquidity constraints
        - Monitor insider ownership and management alignment
        - Watch for catalyst events (earnings, product launches, contracts)

        RISK MANAGEMENT:
        - Maximum 15% per position in portfolio
        - 20% maximum total portfolio risk
        - 5% maximum daily loss limit
        - 15% maximum drawdown before position reduction
        - Position sizing based on volatility and conviction

        TECHNICAL ANALYSIS:
        - Multi-timeframe analysis (daily, weekly, monthly)
        - Volume confirmation essential for entries
        - Moving average convergence for trend identification
        - RSI for overbought/oversold levels (not as entry signal)
        - MACD for momentum confirmation

        FUNDAMENTAL ANALYSIS:
        - Revenue growth >15% annually
        - ROE >15% consistently
        - Debt-to-equity <0.5
        - Current ratio >1.5
        - Insider ownership >10%
        - Institutional ownership <50% (for discovery potential)

        MARKET TIMING:
        - Avoid fighting the trend
        - Wait for confirmation before entry
        - Scale into positions gradually
        - Have predefined exit points before entry
        - Respect stop losses but allow for volatility

        PSYCHOLOGY:
        - Patience is key in small-cap investing
        - Don't chase momentum without fundamentals
        - Take profits when targets are reached
        - Cut losses quickly when wrong
        - Review decisions objectively, not emotionally
        """

    async def analyze_trading_decision(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Generate trading decision with expert reasoning."""

        analysis_prompt = self._build_analysis_prompt(
            symbol, market_data, portfolio_context
        )

        try:
            if not self._initialized or not self.client:
                logger.warning(f"AI analysis for {symbol} - using fallback (no API key)")
                return self._get_fallback_decision(symbol, market_data, portfolio_context)

            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=2000,
                    messages=[{"role": "user", "content": analysis_prompt}]
                )
            )

            decision_text = response.content[0].text
            return self._parse_trading_decision(decision_text)

        except Exception as e:
            logger.error(f"Error in AI analysis for {symbol}: {e}")
            return self._get_fallback_decision(symbol, market_data, portfolio_context)

    def _build_analysis_prompt(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> str:
        """Build the analysis prompt for the AI."""

        return f"""
        {self.experience_context}

        ANALYZE THIS SMALL-CAP TRADING OPPORTUNITY:

        Symbol: {symbol}
        Current Price: ${market_data.get('price', 'N/A')}
        Market Cap: ${market_data.get('market_cap', 'N/A')}
        Average Volume: {market_data.get('volume', 'N/A')}
        Sector: {market_data.get('sector', 'N/A')}

        TECHNICAL DATA:
        - RSI (14): {market_data.get('rsi', 'N/A')}
        - MACD Signal: {market_data.get('macd_signal', 'N/A')}
        - 50-day Moving Average: ${market_data.get('ma_50', 'N/A')}
        - 200-day Moving Average: ${market_data.get('ma_200', 'N/A')}
        - Price vs 50-day MA: {market_data.get('price_vs_ma50', 'N/A')}
        - Volume Ratio (vs 30-day avg): {market_data.get('volume_ratio', 'N/A')}

        FUNDAMENTAL DATA:
        - Revenue Growth (YoY): {market_data.get('revenue_growth', 'N/A')}%
        - ROE: {market_data.get('roe', 'N/A')}%
        - P/E Ratio: {market_data.get('pe_ratio', 'N/A')}
        - Debt-to-Equity: {market_data.get('debt_to_equity', 'N/A')}
        - Current Ratio: {market_data.get('current_ratio', 'N/A')}
        - Insider Ownership: {market_data.get('insider_ownership', 'N/A')}%

        CURRENT PORTFOLIO CONTEXT:
        - Total Portfolio Value: ${portfolio_context.get('total_value', 'N/A')}
        - Cash Available: ${portfolio_context.get('cash_balance', 'N/A')}
        - Current Positions: {portfolio_context.get('position_count', 'N/A')}
        - Portfolio Beta: {portfolio_context.get('beta', 'N/A')}
        - Current Drawdown: {portfolio_context.get('current_drawdown', 'N/A')}%

        RECENT PERFORMANCE:
        - Daily P&L: ${portfolio_context.get('daily_pnl', 'N/A')}
        - Win Rate (30 days): {portfolio_context.get('win_rate', 'N/A')}%
        - Consecutive Losses: {portfolio_context.get('consecutive_losses', 'N/A')}

        MARKET CONDITIONS:
        - S&P 500 Trend: {market_data.get('sp500_trend', 'N/A')}
        - VIX Level: {market_data.get('vix', 'N/A')}
        - Sector Rotation: {market_data.get('sector_rotation', 'N/A')}

        As an expert small-cap trader with 50+ years of experience, provide your analysis in this exact format:

        1. DECISION: [BUY/SELL/HOLD]
        2. CONFIDENCE: [0-100]
        3. POSITION_SIZE: [Percentage of portfolio 0-15%]
        4. ENTRY_PRICE: [Specific price level for entry]
        5. TARGET_PRICE: [Target price with percentage upside]
        6. STOP_LOSS: [Stop loss price with percentage risk]
        7. TIME_HORIZON: [Expected holding period in days/weeks/months]
        8. RATIONALE: [Your detailed reasoning as an experienced trader, minimum 200 words]
        9. RISKS: [3-5 key risks to monitor]
        10. CATALYSTS: [Potential catalysts that could drive the trade]
        11. TECHNICAL_SETUP: [Technical analysis reasoning]
        12. FUNDAMENTAL_THESIS: [Fundamental analysis reasoning]
        13. PORTFOLIO_FIT: [How this fits in the current portfolio]

        Remember: Be conservative with small-cap stocks. Only recommend BUY if you have high conviction. Risk management is paramount.
        """

    def _parse_trading_decision(self, decision_text: str) -> Dict[str, Any]:
        """Parse the AI response into structured decision data."""

        lines = decision_text.strip().split('\n')
        decision = {
            "decision_type": "HOLD",
            "confidence": 50,
            "position_size": 0,
            "entry_price": 0,
            "target_price": 0,
            "stop_loss": 0,
            "time_horizon": "N/A",
            "rationale": "",
            "risks": [],
            "catalysts": [],
            "technical_setup": "",
            "fundamental_thesis": "",
            "portfolio_fit": "",
            "ai_reasoning": decision_text
        }

        try:
            for line in lines:
                line = line.strip()
                if line.startswith('1. DECISION:'):
                    decision['decision_type'] = line.split(': ')[1].strip()
                elif line.startswith('2. CONFIDENCE:'):
                    decision['confidence'] = int(line.split(': ')[1].strip())
                elif line.startswith('3. POSITION_SIZE:'):
                    size_str = line.split(': ')[1].strip()
                    decision['position_size'] = float(size_str.replace('%', ''))
                elif line.startswith('4. ENTRY_PRICE:'):
                    price_str = line.split(': ')[1].strip()
                    decision['entry_price'] = float(price_str.replace('$', ''))
                elif line.startswith('5. TARGET_PRICE:'):
                    price_str = line.split(': ')[1].strip()
                    decision['target_price'] = float(price_str.replace('$', ''))
                elif line.startswith('6. STOP_LOSS:'):
                    price_str = line.split(': ')[1].strip()
                    decision['stop_loss'] = float(price_str.replace('$', ''))
                elif line.startswith('7. TIME_HORIZON:'):
                    decision['time_horizon'] = line.split(': ')[1].strip()
                elif line.startswith('8. RATIONALE:'):
                    # Get all remaining lines as rationale
                    rationale_start = lines.index(line)
                    decision['rationale'] = '\n'.join(lines[rationale_start + 1:]).strip()
                    break

        except Exception as e:
            logger.error(f"Error parsing AI decision: {e}")

        return decision

    def _get_fallback_decision(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Get a conservative fallback decision when AI fails."""

        return {
            "decision_type": "HOLD",
            "confidence": 0,
            "position_size": 0,
            "entry_price": market_data.get('price', 0),
            "target_price": market_data.get('price', 0),
            "stop_loss": market_data.get('price', 0),
            "time_horizon": "N/A",
            "rationale": "AI analysis failed, defaulting to HOLD for safety",
            "risks": ["AI analysis unavailable"],
            "catalysts": [],
            "technical_setup": "Analysis unavailable",
            "fundamental_thesis": "Analysis unavailable",
            "portfolio_fit": "No change recommended",
            "ai_reasoning": "FALLBACK_DECISION"
        }


class FundamentalAnalyst:
    """Specialized fundamental analyst agent."""

    def __init__(self):
        self.api_key = getattr(settings, 'anthropic_api_key', None) or 'demo_key'
        self.client = None
        self.model = "claude-3-5-sonnet-20241022"
        self._initialized = False

        try:
            if self.api_key != 'demo_key':
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self._initialized = True
            else:
                logger.warning("FundamentalAnalyst: API key not configured - demo mode")
        except Exception as e:
            logger.error(f"FundamentalAnalyst init error: {e}")

    async def analyze_fundamentals(
        self,
        symbol: str,
        fundamentals: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze company fundamentals."""

        prompt = f"""
        Analyze these fundamental metrics for {symbol}:

        {fundamentals}

        Provide analysis in this format:
        1. OVERALL_SCORE: [0-100]
        2. GROWTH_POTENTIAL: [Low/Medium/High]
        3. FINANCIAL_HEALTH: [Poor/Fair/Good/Excellent]
        4. VALUATION: [Undervalued/Fair/Overvalued]
        5. KEY_STRENGTHS: [List 3-5 key strengths]
        6. KEY_WEAKNESSES: [List 2-4 key weaknesses]
        7. INVESTMENT_THESIS: [2-3 sentence thesis]
        """

        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=1000,
                    messages=[{"role": "user", "content": prompt}]
                )
            )

            return self._parse_fundamental_analysis(response.content[0].text)

        except Exception as e:
            logger.error(f"Fundamental analysis error for {symbol}: {e}")
            return {"overall_score": 50, "analysis": "Analysis unavailable"}


class TechnicalAnalyst:
    """Specialized technical analyst agent."""

    def __init__(self):
        self.api_key = getattr(settings, 'anthropic_api_key', None) or 'demo_key'
        self.client = None
        self.model = "claude-3-5-sonnet-20241022"
        self._initialized = False

        try:
            if self.api_key != 'demo_key':
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self._initialized = True
            else:
                logger.warning("TechnicalAnalyst: API key not configured - demo mode")
        except Exception as e:
            logger.error(f"TechnicalAnalyst init error: {e}")

    async def analyze_technicals(
        self,
        symbol: str,
        technicals: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Analyze technical indicators."""

        prompt = f"""
        Analyze these technical indicators for {symbol}:

        {technicals}

        Provide analysis in this format:
        1. TREND_DIRECTION: [Strong Up/Up/Sideways/Down/Strong Down]
        2. MOMENTUM: [Strong Bullish/Bullish/Neutral/Bearish/Strong Bearish]
        3. SUPPORT_LEVELS: [List 2-3 support levels]
        4. RESISTANCE_LEVELS: [List 2-3 resistance levels]
        5. ENTRY_POINTS: [Optimal entry levels]
        6. EXIT_POINTS: [Stop loss and target levels]
        7. TECHNICAL_RATING: [0-100]
        """

        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=1000,
                    messages=[{"role": "user", "content": prompt}]
                )
            )

            return self._parse_technical_analysis(response.content[0].text)

        except Exception as e:
            logger.error(f"Technical analysis error for {symbol}: {e}")
            return {"technical_rating": 50, "analysis": "Analysis unavailable"}


class RiskAnalyst:
    """Specialized risk analyst agent."""

    def __init__(self):
        self.api_key = getattr(settings, 'anthropic_api_key', None) or 'demo_key'
        self.client = None
        self.model = "claude-3-5-sonnet-20241022"
        self._initialized = False

        try:
            if self.api_key != 'demo_key':
                self.client = anthropic.Anthropic(api_key=self.api_key)
                self._initialized = True
            else:
                logger.warning("RiskAnalyst: API key not configured - demo mode")
        except Exception as e:
            logger.error(f"RiskAnalyst init error: {e}")

    async def assess_risks(
        self,
        symbol: str,
        market_data: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Assess risks for a trading decision."""

        prompt = f"""
        Assess risks for trading {symbol}:

        Market Data: {market_data}
        Portfolio Context: {portfolio_context}

        Provide risk assessment in this format:
        1. RISK_LEVEL: [Low/Medium/High/Very High]
        2. VOLATILITY_RISK: [0-100]
        3. LIQUIDITY_RISK: [0-100]
        4. PORTFOLIO_RISK: [0-100]
        5. KEY_RISKS: [List 4-6 specific risks]
        6. RISK_MITIGATION: [Risk management strategies]
        7. POSITION_LIMIT: [Recommended max position size %]
        """

        try:
            response = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: self.client.messages.create(
                    model=self.model,
                    max_tokens=1000,
                    messages=[{"role": "user", "content": prompt}]
                )
            )

            return self._parse_risk_assessment(response.content[0].text)

        except Exception as e:
            logger.error(f"Risk assessment error for {symbol}: {e}")
            return {
                "risk_level": "High",
                "volatility_risk": 75,
                "liquidity_risk": 75,
                "portfolio_risk": 75,
                "position_limit": 5
            }
