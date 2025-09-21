#!/usr/bin/env python3
"""Deployment script for the autonomous trading system using Docker."""

import subprocess
import sys
import os
import argparse
from pathlib import Path
import time
import requests
from typing import List, Dict, Any


class TradingSystemDeployer:
    """Handles deployment of the trading system using Docker."""

    def __init__(self, project_root: Path):
        self.project_root = project_root
        self.docker_dir = project_root / "docker"
        self.env_file = project_root / ".env"

    def check_prerequisites(self) -> bool:
        """Check if all prerequisites are met."""

        print("🔍 Checking prerequisites...")

        checks = [
            ("Docker", self._check_docker),
            ("Docker Compose", self._check_docker_compose),
            (".env file", self._check_env_file),
        ]

        all_passed = True
        for name, check_func in checks:
            if check_func():
                print(f"✅ {name}")
            else:
                print(f"❌ {name}")
                all_passed = False

        return all_passed

    def _check_docker(self) -> bool:
        """Check if Docker is installed and running."""
        try:
            result = subprocess.run(
                ["docker", "--version"],
                capture_output=True,
                text=True
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False

    def _check_docker_compose(self) -> bool:
        """Check if Docker Compose is available."""
        try:
            result = subprocess.run(
                ["docker-compose", "--version"],
                capture_output=True,
                text=True
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False

    def _check_env_file(self) -> bool:
        """Check if .env file exists."""
        return self.env_file.exists()

    def create_env_file(self):
        """Create .env file with default values."""

        if self.env_file.exists():
            print("✅ .env file already exists")
            return True

        print("📝 Creating .env file...")

        env_content = """# Trading System Environment Variables
# Copy this file and update with your actual API keys

# Environment
ENVIRONMENT=production
DEBUG=false

# Trading Platform (Alpaca)
ALPACA_API_KEY=your_alpaca_api_key_here
ALPACA_SECRET_KEY=your_alpaca_secret_key_here
ALPACA_BASE_URL=https://paper-api.alpaca.markets

# AI Services
ANTHROPIC_API_KEY=your_anthropic_api_key_here
OPENAI_API_KEY=your_openai_api_key_here

# Data Providers
ALPHA_VANTAGE_API_KEY=your_alpha_vantage_api_key_here
POLYGON_API_KEY=your_polygon_api_key_here
FINNHUB_API_KEY=your_finnhub_api_key_here

# Database
DB_PASSWORD=trading_password_secure
REDIS_PASSWORD=trading_redis_secure

# Security
WEBHOOK_PASSPHRASE=your_secure_webhook_passphrase_here
JWT_SECRET_KEY=your_jwt_secret_key_min_32_chars_long

# Monitoring
GRAFANA_PASSWORD=admin_secure_password

# API Configuration
API_HOST=0.0.0.0
API_PORT=8000
DASHBOARD_PORT=8050

# Logging
LOG_LEVEL=INFO
LOG_FILE=/app/logs/trading.log

# Monitoring
PROMETHEUS_ENABLED=true
METRICS_PORT=9090

# Backup
BACKUP_ENABLED=true
BACKUP_INTERVAL_HOURS=24
"""

        try:
            self.env_file.write_text(env_content)
            print("✅ .env file created successfully")
            print("⚠️  Please edit .env file with your actual API keys before deployment")
            return True
        except Exception as e:
            print(f"❌ Error creating .env file: {e}")
            return False

    def build_images(self) -> bool:
        """Build Docker images."""

        print("🏗️ Building Docker images...")

        try:
            result = subprocess.run(
                ["docker-compose", "build", "--no-cache"],
                cwd=self.docker_dir,
                check=True
            )
            print("✅ Docker images built successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Docker build failed: {e}")
            return False

    def start_services(self, services: List[str] = None) -> bool:
        """Start Docker services."""

        print("🚀 Starting services...")

        cmd = ["docker-compose", "up", "-d"]
        if services:
            cmd.extend(services)

        try:
            result = subprocess.run(cmd, cwd=self.docker_dir, check=True)
            print("✅ Services started successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to start services: {e}")
            return False

    def stop_services(self) -> bool:
        """Stop Docker services."""

        print("🛑 Stopping services...")

        try:
            result = subprocess.run(
                ["docker-compose", "down"],
                cwd=self.docker_dir,
                check=True
            )
            print("✅ Services stopped successfully")
            return True
        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to stop services: {e}")
            return False

    def check_service_health(self, timeout: int = 300) -> Dict[str, Any]:
        """Check if all services are healthy."""

        print("🔍 Checking service health...")

        services = {
            "postgres": {"url": "http://localhost:5432", "port": 5432},
            "redis": {"url": "http://localhost:6379", "port": 6379},
            "trading-app": {"url": "http://localhost:8000/health", "port": 8000},
            "grafana": {"url": "http://localhost:3000", "port": 3000},
            "prometheus": {"url": "http://localhost:9090", "port": 9090}
        }

        start_time = time.time()
        health_status = {}

        while time.time() - start_time < timeout:
            all_healthy = True

            for service, config in services.items():
                try:
                    if service == "postgres":
                        # Check PostgreSQL directly
                        result = subprocess.run(
                            ["docker", "exec", "trading-postgres", "pg_isready", "-U", "trader"],
                            capture_output=True,
                            timeout=5
                        )
                        healthy = result.returncode == 0
                    elif service == "redis":
                        # Check Redis connection
                        result = subprocess.run(
                            ["docker", "exec", "trading-redis", "redis-cli", "ping"],
                            capture_output=True,
                            timeout=5
                        )
                        healthy = result.returncode == 0 and result.stdout.decode().strip() == "PONG"
                    else:
                        # Check HTTP services
                        response = requests.get(config["url"], timeout=5)
                        healthy = response.status_code == 200

                    health_status[service] = healthy

                    if not healthy:
                        all_healthy = False

                except Exception as e:
                    health_status[service] = False
                    all_healthy = False

            if all_healthy:
                print("✅ All services are healthy!")
                return health_status

            print("⏳ Waiting for services to be ready...")
            time.sleep(10)

        print("⚠️ Some services are not healthy after timeout")
        return health_status

    def view_logs(self, service: str = None):
        """View logs for services."""

        if service:
            print(f"📋 Showing logs for {service}...")
            cmd = ["docker-compose", "logs", "-f", service]
        else:
            print("📋 Showing logs for all services...")
            cmd = ["docker-compose", "logs", "-f"]

        try:
            subprocess.run(cmd, cwd=self.docker_dir)
        except KeyboardInterrupt:
            print("\n📋 Log viewing stopped")

    def backup_database(self):
        """Create a database backup."""

        print("💾 Creating database backup...")

        try:
            # Create backup directory
            backup_dir = self.project_root / "backups"
            backup_dir.mkdir(exist_ok=True)

            # Generate backup filename
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            backup_file = backup_dir / f"trading_db_backup_{timestamp}.sql"

            # Create backup using docker exec
            result = subprocess.run([
                "docker", "exec", "trading-postgres",
                "pg_dump", "-U", "trader", "-d", "trading_db"
            ], capture_output=True, text=True, cwd=self.project_root)

            if result.returncode == 0:
                backup_file.write_text(result.stdout)
                print(f"✅ Database backup created: {backup_file}")
                return True
            else:
                print(f"❌ Database backup failed: {result.stderr}")
                return False

        except Exception as e:
            print(f"❌ Error creating backup: {e}")
            return False

    def deploy(self, skip_build: bool = False) -> bool:
        """Full deployment process."""

        print("🚀 Starting deployment of Autonomous Trading System")
        print("=" * 60)

        if not self.check_prerequisites():
            print("\n❌ Prerequisites not met. Please resolve issues and try again.")
            return False

        if not self.create_env_file():
            print("\n❌ Failed to create .env file")
            return False

        if not skip_build:
            if not self.build_images():
                print("\n❌ Failed to build Docker images")
                return False

        if not self.start_services():
            print("\n❌ Failed to start services")
            return False

        print("\n⏳ Waiting for services to be ready...")
        health_status = self.check_service_health()

        if all(health_status.values()):
            print("\n🎉 Deployment completed successfully!")
            print("\n📊 Service Status:")
            for service, healthy in health_status.items():
                status = "✅" if healthy else "❌"
                print(f"  {status} {service}")

            print("\n🌐 Access URLs:")
            print("  📊 Dashboard: http://localhost:8050")
            print("  🔧 Grafana: http://localhost:3000")
            print("  📈 Prometheus: http://localhost:9090")
            print("  📋 Logs: Run 'python scripts/deploy.py --logs'")

            print("\n⚠️  Next steps:")
            print("  1. Update .env file with your API keys")
            print("  2. Restart services: docker-compose restart")
            print("  3. Check logs for any issues")

            return True
        else:
            print("\n⚠️ Some services failed to start:")
            for service, healthy in health_status.items():
                if not healthy:
                    print(f"  ❌ {service}")
            return False


def main():
    """Main deployment function."""

    parser = argparse.ArgumentParser(description="Deploy Autonomous Trading System")
    parser.add_argument(
        "--build-only",
        action="store_true",
        help="Only build Docker images"
    )
    parser.add_argument(
        "--skip-build",
        action="store_true",
        help="Skip building images (use existing)"
    )
    parser.add_argument(
        "--logs",
        help="View logs for specific service"
    )
    parser.add_argument(
        "--backup",
        action="store_true",
        help="Create database backup"
    )

    args = parser.parse_args()

    # Get project root
    project_root = Path(__file__).parent.parent
    deployer = TradingSystemDeployer(project_root)

    if args.logs:
        deployer.view_logs(args.logs)
        return 0

    if args.backup:
        if deployer.backup_database():
            print("✅ Backup completed successfully")
        else:
            print("❌ Backup failed")
        return 0

    if args.build_only:
        if deployer.build_images():
            print("✅ Images built successfully")
            return 0
        else:
            print("❌ Build failed")
            return 1

    # Full deployment
    if deployer.deploy(skip_build=args.skip_build):
        return 0
    else:
        return 1


if __name__ == "__main__":
    sys.exit(main())
