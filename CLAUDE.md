# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is an autonomous stock trading system that combines AI-powered decision making with human-supervised trade execution. The system focuses on small-cap stocks (~$250M-$2B market cap) using Alpaca's paper trading platform with a $10,000 starting balance.

**Important**: This system requires human approval for all trading decisions per Anthropic's usage policies. The AI components generate recommendations that must be reviewed and approved by humans.

## Core Architecture

```
autonomous_trader/
├── src/
│   ├── ai/                    # Claude AI integration and decision engine
│   ├── core/                  # Event system, scheduler, state management
│   ├── data/                  # Market data providers and storage
│   └── trading/               # Alpaca client, portfolio and risk management
├── config/                    # Settings and credential management
├── scripts/                   # Deployment and database setup
├── tests/                     # Test suite with pytest
└── .env                       # Environment configuration
```

## Development Commands

### Initial Setup
```bash
# Setup virtual environment and dependencies
python setup.py

# Activate virtual environment
# Windows:
.\venv\Scripts\activate
# Linux/Mac:
source venv/bin/activate

# Setup database (requires PostgreSQL)
python scripts/setup_database.py
```

### Testing
```bash
# Run all tests
python scripts/run_tests.py

# Run specific test categories
pytest -m unit           # Unit tests only
pytest -m integration    # Integration tests only
pytest -m slow          # Slow running tests
pytest -m asyncio       # Async tests

# Run with coverage
pytest --cov=src tests/
```

### Daily Operations
```bash
# Start the trading system
python src/main.py

# Run initial deployment (first time setup)
python scripts/initial_deployment.py

# Deploy with testing
python scripts/deploy_and_test.py
```

### Data and Analysis
```bash
# Access dashboard (when running)
# http://localhost:8050

# Check system health
# http://localhost:8000/health

# View logs
tail -f logs/trading.log
```

## Key Configuration

### Required Environment Variables (.env)
- `ALPACA_API_KEY` / `ALPACA_SECRET_KEY`: Alpaca trading API credentials
- `ANTHROPIC_API_KEY`: Claude AI API key for decision making
- `ALPHA_VANTAGE_API_KEY`: Market data provider
- `DATABASE_URL`: PostgreSQL connection string
- `WEBHOOK_PASSPHRASE`: Security for webhook triggers

### Trading Parameters
- `MAX_PORTFOLIO_RISK=0.20`: Maximum portfolio risk (20%)
- `MAX_POSITION_SIZE=0.15`: Maximum single position size (15%)
- `TARGET_PORTFOLIO_SIZE=10`: Target number of positions
- `MIN_MARKET_CAP=250000000`: Minimum market cap for small-cap filter ($250M)
- `MAX_MARKET_CAP=2000000000`: Maximum market cap filter ($2B)

## AI Integration Architecture

### Decision Engine Components
- **trader_persona.py**: Expert trader AI persona with risk management focus
- **decision_engine.py**: Multi-agent system for market analysis
- **code_generator.py**: Coding agent for custom analysis scripts

### Daily Analysis Workflow
1. **Market Data Ingestion**: Collect overnight news, pre-market data
2. **Portfolio Health Check**: Analyze current positions and risk metrics
3. **Strategy Signal Generation**: Technical and fundamental analysis
4. **Risk Assessment**: Position sizing with Kelly Criterion
5. **Human Approval Interface**: Present recommendations for approval
6. **Execution Monitoring**: Track fills and update portfolio state

### Memory Management
The system uses external memory via MCP servers for persistent context across sessions. Trading decisions, performance metrics, and strategy effectiveness are stored and retrieved for continuous learning.

## Data Sources and APIs

- **Alpaca Markets**: Primary trading platform (paper trading)
- **Alpha Vantage**: Market data and technical indicators
- **SEC API**: Fundamental data for small-cap analysis
- **Polygon.io**: Real-time and historical market data (if configured)

## Risk Management Framework

### Multi-Layer Controls
- **Position Sizing**: Kelly Criterion with conservative scaling (25% of full Kelly)
- **Portfolio Risk**: Maximum 20% total portfolio risk exposure
- **Daily Loss Limits**: 5% daily loss circuit breaker
- **Correlation Limits**: Maximum 70% correlation between positions
- **Liquidity Checks**: Maximum 10% of average daily volume

### Emergency Stop Conditions
- 15% maximum drawdown triggers position liquidation
- 5+ consecutive losses pause trading
- System health failures trigger automatic safety mode

## Testing Strategy

### Test Categories
- **Unit Tests**: Individual component testing
- **Integration Tests**: API and database connectivity
- **Mock Tests**: Simulated trading scenarios
- **Async Tests**: Event-driven component testing

### Key Test Files
- `tests/test_ai/`: AI decision engine testing
- `tests/test_trading/`: Alpaca client and portfolio management
- `tests/test_data/`: Data provider and storage testing
- `tests/test_core/`: Core system component testing

## Monitoring and Observability

### Metrics Collection
- **Prometheus**: System metrics and trading performance
- **Grafana**: Dashboard visualization (port 3000)
- **Structured Logging**: JSON logs in `logs/trading.log`

### Key Metrics
- Portfolio value and daily P&L
- Trade execution latency
- AI decision confidence scores
- Risk metric tracking (drawdown, Sharpe ratio)

## Deployment Architecture

### Development Environment
- Local development with paper trading
- SQLite for development database
- Streamlit dashboard for rapid prototyping

### Production Considerations
- Docker containerization (see `docker/` directory)
- PostgreSQL with TimescaleDB for time-series data
- Redis for caching and session management
- nginx for reverse proxy and SSL termination

## Security Considerations

- All API keys stored in environment variables
- JWT authentication for dashboard access
- Webhook validation with secure passphrases
- No sensitive data in logs or version control
- Regular credential rotation recommended

## Common Development Tasks

### Adding New Trading Strategies
1. Create strategy module in `src/ai/strategies/`
2. Implement decision logic with Claude AI integration
3. Add risk parameters to configuration
4. Write unit tests for strategy logic
5. Update portfolio manager to include new strategy

### Integrating New Data Sources
1. Create provider module in `src/data/providers/`
2. Implement standardized data interface
3. Add API credentials to environment configuration
4. Write integration tests for data reliability
5. Update data manager routing

### Modifying Risk Parameters
1. Update settings in `config/settings.py`
2. Modify risk manager validation logic
3. Update test cases for new limits
4. Document changes in trading plan
5. Test with paper trading before production

## Important Notes

- **Human Oversight Required**: All trading decisions must be approved by humans
- **Paper Trading Only**: System configured for Alpaca paper trading environment
- **Small-Cap Focus**: Filtering logic targets $250M-$2B market cap stocks
- **Daily Operation**: System designed for once-daily analysis and trading
- **Risk-First Approach**: Multiple safety mechanisms prevent excessive losses