"""Settings configuration for the autonomous trading system."""

import os
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field
from dotenv import load_dotenv

# Explicitly load .env file before Pydantic initialization
load_dotenv('.env', override=True)


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # Environment
    environment: str = Field(default="development", env="ENVIRONMENT")
    debug: bool = Field(default=False, env="DEBUG")

    # API Keys and Credentials
    alpaca_api_key: str = Field(..., env="ALPACA_API_KEY")
    alpaca_secret_key: str = Field(..., env="ALPACA_SECRET_KEY")
    alpaca_base_url: str = Field(
        default="https://paper-api.alpaca.markets",
        env="ALPACA_BASE_URL"
    )

    # AI Services
    anthropic_api_key: str = Field(..., env="ANTHROPIC_API_KEY")
    openai_api_key: Optional[str] = Field(default=None, env="OPENAI_API_KEY")

    # Data Providers
    alpha_vantage_api_key: str = Field(..., env="ALPHA_VANTAGE_API_KEY")
    polygon_api_key: Optional[str] = Field(default=None, env="POLYGON_API_KEY")
    finnhub_api_key: Optional[str] = Field(default=None, env="FINNHUB_API_KEY")

    # Database
    database_url: str = Field(
        default="postgresql://trader:password@localhost/trading_db",
        env="DATABASE_URL"
    )

    # Redis
    redis_url: str = Field(default="redis://localhost:6379", env="REDIS_URL")

    # Webhook Security
    webhook_passphrase: str = Field(..., env="WEBHOOK_PASSPHRASE")

    # JWT Configuration
    jwt_secret_key: str = Field(..., env="JWT_SECRET_KEY")
    jwt_algorithm: str = Field(default="HS256", env="JWT_ALGORITHM")

    # Trading Parameters
    max_portfolio_risk: float = Field(default=0.20, env="MAX_PORTFOLIO_RISK")
    max_position_size: float = Field(default=0.15, env="MAX_POSITION_SIZE")
    max_daily_loss: float = Field(default=0.05, env="MAX_DAILY_LOSS")
    max_drawdown: float = Field(default=0.15, env="MAX_DRAWDOWN")

    # Portfolio Settings
    target_portfolio_size: int = Field(default=10, env="TARGET_PORTFOLIO_SIZE")
    rebalance_threshold: float = Field(default=0.05, env="REBALANCE_THRESHOLD")
    cash_reserve_percentage: float = Field(default=0.10, env="CASH_RESERVE_PERCENTAGE")

    # Small-Cap Filters
    min_market_cap: int = Field(default=250_000_000, env="MIN_MARKET_CAP")
    max_market_cap: int = Field(default=2_000_000_000, env="MAX_MARKET_CAP")
    min_daily_volume: int = Field(default=500_000, env="MIN_DAILY_VOLUME")
    min_dollar_volume: int = Field(default=1_000_000, env="MIN_DOLLAR_VOLUME")

    # API Configuration
    api_host: str = Field(default="0.0.0.0", env="API_HOST")
    api_port: int = Field(default=8000, env="API_PORT")
    dashboard_port: int = Field(default=8050, env="DASHBOARD_PORT")

    # Logging
    log_level: str = Field(default="INFO", env="LOG_LEVEL")
    log_file: str = Field(default="logs/trading.log", env="LOG_FILE")

    # Monitoring
    prometheus_enabled: bool = Field(default=True, env="PROMETHEUS_ENABLED")
    metrics_port: int = Field(default=9090, env="METRICS_PORT")

    # Backup
    backup_enabled: bool = Field(default=True, env="BACKUP_ENABLED")
    backup_interval_hours: int = Field(default=24, env="BACKUP_INTERVAL_HOURS")

    class Config:
        env_file = ".env"
        case_sensitive = False


# Debug: Print environment variables
import logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

logger.info(f"DEBUG: Current working directory: {os.getcwd()}")

# Check before dotenv load
alpaca_key_before = os.getenv('ALPACA_API_KEY', 'NOT_SET')
logger.info(f"DEBUG: BEFORE dotenv - ALPACA_API_KEY length: {len(alpaca_key_before)}")

# Load dotenv again with debug
from dotenv import load_dotenv
result = load_dotenv('.env', override=True)
logger.info(f"DEBUG: dotenv load result: {result}")

# Check after dotenv load
alpaca_key = os.getenv('ALPACA_API_KEY', 'NOT_SET')
anthropic_key = os.getenv('ANTHROPIC_API_KEY', 'NOT_SET')
logger.info(f"DEBUG: AFTER dotenv - ALPACA_API_KEY length: {len(alpaca_key)}, value: {alpaca_key[:15]}...")
logger.info(f"DEBUG: AFTER dotenv - ANTHROPIC_API_KEY length: {len(anthropic_key)}, value: {anthropic_key[:15]}...")
logger.info(f"DEBUG: All env vars with 'API': {[k for k in os.environ.keys() if 'API' in k]}")
logger.info(f"DEBUG: .env file exists: {os.path.exists('.env')}")
if os.path.exists('.env'):
    with open('.env', 'r') as f:
        env_content = f.read()[:200]  # First 200 chars
        logger.info(f"DEBUG: .env file content preview: {env_content}")
        logger.info(f"DEBUG: .env file contains ALPACA_API_KEY: {'ALPACA_API_KEY' in env_content}")
        logger.info(f"DEBUG: .env file contains ANTHROPIC_API_KEY: {'ANTHROPIC_API_KEY' in env_content}")

# Global settings instance
try:
    settings = Settings()
    logger.info("DEBUG: Settings initialized successfully")
except Exception as e:
    logger.error(f"DEBUG: Settings initialization failed: {e}")
    # Create a fallback settings object for demo mode
    settings = type('Settings', (), {
        'alpaca_api_key': 'demo_key',
        'alpaca_secret_key': 'demo_secret',
        'anthropic_api_key': 'demo_key'
    })()
