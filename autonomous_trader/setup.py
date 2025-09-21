#!/usr/bin/env python3
"""Setup script for the autonomous trading system."""

import subprocess
import sys
import os
import platform
from pathlib import Path

def run_command(command, description):
    """Run a shell command and handle errors."""
    print(f"\n🚀 {description}")
    print(f"Running: {command}")

    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed")
        print(f"Error: {e.stderr}")
        return False

def check_python_version():
    """Check if Python version is compatible."""
    print("\n🔍 Checking Python version...")

    version = sys.version_info
    if version.major == 3 and version.minor >= 10:
        print(f"✅ Python {version.major}.{version.minor}.{version.micro} is compatible")
        return True
    else:
        print(f"❌ Python {version.major}.{version.minor}.{version.micro} is not compatible")
        print("❌ This system requires Python 3.10 or higher")
        return False

def create_virtual_environment():
    """Create virtual environment if it doesn't exist."""
    venv_path = Path("venv")

    if venv_path.exists():
        print("\n✅ Virtual environment already exists")
        return True

    print("\n🏗️ Creating virtual environment...")
    # Use pythonw.exe on Windows to avoid issues with spaces in path
    python_cmd = sys.executable
    if platform.system() == "Windows" and " " in python_cmd:
        python_cmd = python_cmd.replace("python.exe", "pythonw.exe")

    return run_command(f"\"{python_cmd}\" -m venv venv", "Virtual environment creation")

def install_dependencies():
    """Install Python dependencies."""
    print("\n📦 Installing Python dependencies...")

    # Use sys.executable to get the current Python interpreter
    python_cmd = sys.executable
    if platform.system() == "Windows" and " " in python_cmd:
        python_cmd = python_cmd.replace("python.exe", "pythonw.exe")

    commands = [
        (f"\"{python_cmd}\" -m pip install --upgrade pip", "Upgrading pip"),
        (f"\"{python_cmd}\" -m pip install -r requirements.txt", "Installing requirements"),
    ]

    for command, description in commands:
        if not run_command(command, description):
            return False

    return True

def setup_database():
    """Setup PostgreSQL database."""
    print("\n🗄️ Setting up database...")

    # Check if PostgreSQL is running
    try:
        import psycopg2
        print("✅ PostgreSQL libraries available")
    except ImportError:
        print("⚠️ PostgreSQL not available - database features will be limited")
        return True

    # Try to run database setup
    try:
        result = run_command("python scripts/setup_database.py", "Database setup")
        return result
    except Exception as e:
        print(f"⚠️ Database setup failed: {e}")
        print("⚠️ You can run database setup later with: python scripts/setup_database.py")
        return True

def create_env_file():
    """Create .env file if it doesn't exist."""
    env_file = Path(".env")

    if env_file.exists():
        print("\n✅ .env file already exists")
        return True

    print("\n📝 Creating .env file...")

    env_content = """# Environment Configuration
ENVIRONMENT=development
DEBUG=true

# Trading Platform (Alpaca) - Get these from https://alpaca.markets/
ALPACA_API_KEY=your_alpaca_api_key_here
ALPACA_SECRET_KEY=your_alpaca_secret_key_here
ALPACA_BASE_URL=https://paper-api.alpaca.markets

# AI Services - Get these from the respective platforms
ANTHROPIC_API_KEY=your_anthropic_api_key_here
OPENAI_API_KEY=your_openai_api_key_here

# Data Providers
ALPHA_VANTAGE_API_KEY=your_alpha_vantage_api_key_here
POLYGON_API_KEY=your_polygon_api_key_here
FINNHUB_API_KEY=your_finnhub_api_key_here

# Database
DATABASE_URL=postgresql://trader:password@localhost/trading_db
REDIS_URL=redis://localhost:6379

# Security
WEBHOOK_PASSPHRASE=your_secure_webhook_passphrase_here
JWT_SECRET_KEY=your_jwt_secret_key_here
JWT_ALGORITHM=HS256

# Trading Parameters
MAX_PORTFOLIO_RISK=0.20
MAX_POSITION_SIZE=0.15
MAX_DAILY_LOSS=0.05
MAX_DRAWDOWN=0.15

# Portfolio Settings
TARGET_PORTFOLIO_SIZE=10
REBALANCE_THRESHOLD=0.05
CASH_RESERVE_PERCENTAGE=0.10

# Small-Cap Filters
MIN_MARKET_CAP=250000000
MAX_MARKET_CAP=2000000000
MIN_DAILY_VOLUME=500000
MIN_DOLLAR_VOLUME=1000000

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
DASHBOARD_PORT=8050

# Logging
LOG_LEVEL=INFO
LOG_FILE=logs/trading.log

# Monitoring
PROMETHEUS_ENABLED=true
METRICS_PORT=9090

# Backup
BACKUP_ENABLED=true
BACKUP_INTERVAL_HOURS=24
"""

    try:
        env_file.write_text(env_content)
        print("✅ .env file created successfully")
        print("⚠️ Please edit .env file with your actual API keys")
        return True
    except Exception as e:
        print(f"❌ Error creating .env file: {e}")
        return False

def main():
    """Main setup function."""
    print("🤖 Autonomous Trading System Setup")
    print("=" * 50)

    if not check_python_version():
        print("\n❌ Setup aborted due to incompatible Python version")
        return 1

    steps = [
        ("Create virtual environment", create_virtual_environment),
        ("Create .env file", create_env_file),
        ("Install dependencies", install_dependencies),
        ("Setup database", setup_database),
    ]

    success_count = 0
    for description, step_function in steps:
        if step_function():
            success_count += 1
        else:
            print(f"\n⚠️ {description} failed, but setup can continue")

    print("\n" + "=" * 50)
    print(f"Setup completed: {success_count}/{len(steps)} steps successful")

    if success_count == len(steps):
        print("\n🎉 Setup completed successfully!")
        print("\nNext steps:")
        print("1. Edit .env file with your API keys")
        print("2. Activate virtual environment:")
        if platform.system() == "Windows":
            print("   .\\venv\\Scripts\\activate")
        else:
            print("   source venv/bin/activate")
        print("3. Run: python scripts/initial_deployment.py")
        print("4. Access dashboard at http://localhost:8050")
        print("5. Monitor logs in the logs/ directory")
    else:
        print("\n⚠️ Setup completed with some issues")
        print("Please check the errors above and try to resolve them")

    return 0 if success_count == len(steps) else 1

if __name__ == "__main__":
    sys.exit(main())
