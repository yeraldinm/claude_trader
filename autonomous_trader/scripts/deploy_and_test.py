#!/usr/bin/env python3
"""Complete deployment and testing script for the autonomous trading system."""

import subprocess
import sys
import os
import time
import requests
import json
from pathlib import Path
from typing import Dict, Any, List
import asyncio


class TradingSystemTester:
    """Complete testing suite for the autonomous trading system."""

    def __init__(self):
        self.base_url = "http://localhost:8000"
        self.dashboard_url = "http://localhost:8050"
        self.project_root = Path(__file__).parent.parent

    def run_prerequisites_check(self) -> bool:
        """Check if all prerequisites are met."""
        print("🔍 Checking prerequisites...")

        checks = [
            ("Python 3.10+", self._check_python_version),
            ("Docker", self._check_docker),
            ("Docker Compose", self._check_docker_compose),
            ("Environment file", self._check_env_file),
            ("Required directories", self._check_directories)
        ]

        all_passed = True
        for check_name, check_func in checks:
            if check_func():
                print(f"✅ {check_name}")
            else:
                print(f"❌ {check_name}")
                all_passed = False

        return all_passed

    def _check_python_version(self) -> bool:
        """Check Python version."""
        version = sys.version_info
        return version.major == 3 and version.minor >= 10

    def _check_docker(self) -> bool:
        """Check if Docker is installed."""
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
        return (self.project_root / ".env").exists()

    def _check_directories(self) -> bool:
        """Check if required directories exist."""
        required_dirs = ["logs", "backups", "data"]
        return all((self.project_root / d).exists() for d in required_dirs)

    def create_env_file(self) -> bool:
        """Create .env file if it doesn't exist."""
        env_file = self.project_root / ".env"

        if env_file.exists():
            print("✅ .env file already exists")
            return True

        print("📝 Creating .env file...")

        env_content = """# Trading System Environment Variables
# Update these with your actual API keys

# Environment
ENVIRONMENT=production
DEBUG=false

# Trading Platform (Alpaca) - Get from https://alpaca.markets
ALPACA_API_KEY=PK_TEST_KEY_HERE
ALPACA_SECRET_KEY=SK_TEST_KEY_HERE
ALPACA_BASE_URL=https://paper-api.alpaca.markets

# AI Services - Get from respective platforms
ANTHROPIC_API_KEY=sk-ant-api03-TEST_KEY_HERE
OPENAI_API_KEY=sk-TEST_KEY_HERE

# Data Providers
ALPHA_VANTAGE_API_KEY=TEST_KEY_HERE
POLYGON_API_KEY=TEST_KEY_HERE
FINNHUB_API_KEY=TEST_KEY_HERE

# Database
DB_PASSWORD=trading_password_secure
REDIS_PASSWORD=trading_redis_secure

# Security
WEBHOOK_PASSPHRASE=your_secure_webhook_passphrase_here_32_chars_min
JWT_SECRET_KEY=your_jwt_secret_key_here_must_be_32_chars_or_more
JWT_ALGORITHM=HS256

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
            env_file.write_text(env_content)
            print("✅ .env file created successfully")
            print("⚠️  Please update .env file with your actual API keys")
            return True
        except Exception as e:
            print(f"❌ Error creating .env file: {e}")
            return False

    def build_and_start_services(self) -> bool:
        """Build and start all Docker services."""
        print("🏗️ Building and starting services...")

        try:
            # Build images
            print("Building Docker images...")
            result = subprocess.run(
                ["docker-compose", "build", "--no-cache"],
                cwd=self.project_root / "docker",
                check=True
            )

            # Start services
            print("Starting services...")
            result = subprocess.run(
                ["docker-compose", "up", "-d"],
                cwd=self.project_root / "docker",
                check=True
            )

            print("✅ Services started successfully")
            return True

        except subprocess.CalledProcessError as e:
            print(f"❌ Failed to build/start services: {e}")
            return False

    def wait_for_services(self, timeout: int = 300) -> bool:
        """Wait for all services to be healthy."""
        print(f"⏳ Waiting for services to be ready (timeout: {timeout}s)...")

        start_time = time.time()

        while time.time() - start_time < timeout:
            try:
                # Check main API
                response = requests.get(f"{self.base_url}/health", timeout=5)
                if response.status_code == 200:
                    print("✅ API server is healthy")

                    # Check dashboard
                    try:
                        response = requests.get(f"{self.dashboard_url}/", timeout=5)
                        if response.status_code == 200:
                            print("✅ Dashboard is accessible")
                            return True
                    except:
                        print("⏳ Dashboard still starting...")

                print("⏳ Services still starting...")
                time.sleep(10)

            except Exception as e:
                print(f"⏳ Waiting for services... ({time.time() - start_time:.0f}s)")
                time.sleep(10)

        print("⚠️ Some services may not be fully ready")
        return False

    def run_health_checks(self) -> Dict[str, Any]:
        """Run comprehensive health checks."""
        print("🔍 Running health checks...")

        health_results = {
            "api_health": False,
            "dashboard_access": False,
            "database_connection": False,
            "system_status": {},
            "performance_metrics": {},
            "security_checks": {},
            "compliance_status": {}
        }

        try:
            # API health check
            response = requests.get(f"{self.base_url}/health", timeout=5)
            health_results["api_health"] = response.status_code == 200
            print(f"API Health: {'✅' if health_results['api_health'] else '❌'}")

            # Dashboard access check
            response = requests.get(f"{self.dashboard_url}/", timeout=5)
            health_results["dashboard_access"] = response.status_code == 200
            print(f"Dashboard Access: {'✅' if health_results['dashboard_access'] else '❌'}")

            # System status check
            response = requests.get(f"{self.base_url}/status", timeout=5)
            if response.status_code == 200:
                status_data = response.json()
                health_results["system_status"] = status_data
                print("System Status: ✅")
                print(f"  - Trading Enabled: {status_data.get('trading', {}).get('enabled', False)}")
                portfolio_value = status_data.get('portfolio', {}).get('total_value', 0)
                print(f"  - Portfolio Value: ${portfolio_value:.2f}")
                print(f"  - Emergency Stop: {status_data.get('system', {}).get('emergency_stop', False)}")

            # Performance metrics check
            response = requests.get(f"{self.base_url}/api/dashboard/performance", timeout=5)
            if response.status_code == 200:
                perf_data = response.json()
                health_results["performance_metrics"] = perf_data
                print("Performance Metrics: ✅")

            # Security check
            response = requests.get(f"{self.base_url}/api/dashboard/risk-report", timeout=5)
            if response.status_code == 200:
                risk_data = response.json()
                health_results["security_checks"] = risk_data
                print("Security Checks: ✅")

            # Compliance check
            response = requests.get(f"{self.base_url}/api/dashboard/system-status", timeout=5)
            if response.status_code == 200:
                compliance_data = response.json()
                health_results["compliance_status"] = compliance_data
                print("Compliance Status: ✅")

        except Exception as e:
            print(f"❌ Health check error: {e}")

        return health_results

    def test_api_endpoints(self) -> Dict[str, Any]:
        """Test API endpoints."""
        print("🔧 Testing API endpoints...")

        test_results = {}

        endpoints = [
            ("/health", "GET"),
            ("/status", "GET"),
            ("/api/dashboard/portfolio", "GET"),
            ("/api/dashboard/performance", "GET"),
            ("/api/dashboard/ai-decisions", "GET"),
            ("/api/dashboard/screening-results", "GET"),
            ("/api/dashboard/system-status", "GET")
        ]

        for endpoint, method in endpoints:
            try:
                url = f"{self.base_url}{endpoint}"
                response = requests.request(method, url, timeout=10)

                test_results[endpoint] = {
                    "status_code": response.status_code,
                    "success": response.status_code == 200,
                    "response_time": response.elapsed.total_seconds()
                }

                status = "✅" if response.status_code == 200 else "❌"
                print(f"  {status} {method} {endpoint} ({response.status_code}) - {response.elapsed.total_seconds():.2f}s")

            except Exception as e:
                test_results[endpoint] = {
                    "success": False,
                    "error": str(e)
                }
                print(f"  ❌ {method} {endpoint} - Error: {e}")

        return test_results

    def test_dashboard_functionality(self) -> Dict[str, Any]:
        """Test dashboard functionality."""
        print("📊 Testing dashboard functionality...")

        test_results = {}

        try:
            # Test main dashboard page
            response = requests.get(f"{self.dashboard_url}/", timeout=10)
            test_results["dashboard_main"] = {
                "success": response.status_code == 200,
                "status_code": response.status_code,
                "response_time": response.elapsed.total_seconds()
            }

            # Test dashboard API endpoints
            api_endpoints = [
                "/api/dashboard/portfolio",
                "/api/dashboard/performance",
                "/api/dashboard/ai-decisions",
                "/api/dashboard/system-status"
            ]

            for endpoint in api_endpoints:
                try:
                    url = f"{self.dashboard_url}{endpoint}"
                    response = requests.get(url, timeout=10)

                    test_results[f"dashboard_{endpoint.replace('/', '_').strip('_')}"] = {
                        "success": response.status_code == 200,
                        "status_code": response.status_code,
                        "response_time": response.elapsed.total_seconds()
                    }
                except Exception as e:
                    test_results[f"dashboard_{endpoint.replace('/', '_').strip('_')}"] = {
                        "success": False,
                        "error": str(e)
                    }

        except Exception as e:
            test_results["dashboard_error"] = str(e)

        return test_results

    def test_ai_functionality(self) -> Dict[str, Any]:
        """Test AI functionality."""
        print("🤖 Testing AI functionality...")

        test_results = {}

        try:
            # Test AI decisions endpoint
            response = requests.get(f"{self.base_url}/api/dashboard/ai-decisions", timeout=10)
            if response.status_code == 200:
                data = response.json()
                decisions = data.get("decisions", [])

                test_results["ai_decisions"] = {
                    "success": True,
                    "decisions_count": len(decisions),
                    "sample_decision": decisions[0] if decisions else None
                }
                print(f"  ✅ AI decisions endpoint working ({len(decisions)} decisions)")
            else:
                test_results["ai_decisions"] = {
                    "success": False,
                    "error": f"Status code: {response.status_code}"
                }

        except Exception as e:
            test_results["ai_decisions"] = {
                "success": False,
                "error": str(e)
            }

        return test_results

    def test_trading_simulation(self) -> Dict[str, Any]:
        """Test trading simulation."""
        print("📈 Testing trading simulation...")

        test_results = {}

        try:
            # Test portfolio data
            response = requests.get(f"{self.base_url}/api/dashboard/portfolio", timeout=10)
            if response.status_code == 200:
                portfolio_data = response.json()
                positions = portfolio_data.get("positions", [])

                test_results["portfolio"] = {
                    "success": True,
                    "positions_count": len(positions),
                    "total_value": portfolio_data.get("summary", {}).get("total_value", 0)
                }
                print(f"  ✅ Portfolio data retrieved ({len(positions)} positions)")
            else:
                test_results["portfolio"] = {
                    "success": False,
                    "error": f"Status code: {response.status_code}"
                }

        except Exception as e:
            test_results["portfolio"] = {
                "success": False,
                "error": str(e)
            }

        return test_results

    def generate_test_report(self, test_results: Dict[str, Any]) -> str:
        """Generate comprehensive test report."""

        report = []
        report.append("=" * 60)
        report.append("🤖 AUTONOMOUS TRADING SYSTEM - TEST REPORT")
        report.append("=" * 60)
        report.append(f"Generated: {time.strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("")

        # Overall status
        success_count = sum(1 for result in test_results.values() if isinstance(result, dict) and result.get("success", False))
        total_tests = len(test_results)

        report.append(f"Overall Status: {success_count}/{total_tests} tests passed")
        report.append("")

        # Detailed results
        for test_name, result in test_results.items():
            if isinstance(result, dict):
                if result.get("success", False):
                    report.append(f"✅ {test_name.upper()}")
                    if "positions_count" in result:
                        report.append(f"   Positions: {result['positions_count']}")
                    if "decisions_count" in result:
                        report.append(f"   AI Decisions: {result['decisions_count']}")
                    if "total_value" in result:
                        report.append(f"   Portfolio Value: ${result['total_value']:.2f}")
                else:
                    report.append(f"❌ {test_name.upper()}")
                    if "error" in result:
                        report.append(f"   Error: {result['error']}")
            else:
                report.append(f"❌ {test_name.upper()}: {result}")

        report.append("")
        report.append("=" * 60)

        return "\n".join(report)

    def deploy_and_test(self) -> int:
        """Complete deployment and testing process."""

        print("🚀 AUTONOMOUS TRADING SYSTEM - DEPLOYMENT & TESTING")
        print("=" * 60)

        # Step 1: Prerequisites check
        if not self.run_prerequisites_check():
            print("\n❌ Prerequisites not met. Please resolve issues and try again.")
            return 1

        # Step 2: Create environment file
        if not self.create_env_file():
            print("\n❌ Failed to create environment file")
            return 1

        # Step 3: Build and start services
        if not self.build_and_start_services():
            print("\n❌ Failed to build and start services")
            return 1

        # Step 4: Wait for services to be ready
        if not self.wait_for_services():
            print("\n⚠️ Some services may not be fully ready, but continuing with tests...")

        # Step 5: Run comprehensive tests
        print("\n🧪 RUNNING COMPREHENSIVE TESTS")
        print("-" * 40)

        test_results = {}

        # Health checks
        test_results.update({
            "health_checks": self.run_health_checks()
        })

        # API tests
        test_results.update({
            "api_tests": self.test_api_endpoints()
        })

        # Dashboard tests
        test_results.update({
            "dashboard_tests": self.test_dashboard_functionality()
        })

        # AI tests
        test_results.update({
            "ai_tests": self.test_ai_functionality()
        })

        # Trading tests
        test_results.update({
            "trading_tests": self.test_trading_simulation()
        })

        # Step 6: Generate and display report
        print("\n📊 TEST RESULTS")
        print("-" * 40)
        print(self.generate_test_report(test_results))

        # Step 7: Success check
        success_tests = [
            result for result in test_results.values()
            if isinstance(result, dict) and result.get("success", False)
        ]

        if len(success_tests) >= len(test_results) * 0.8:  # 80% success rate
            print("\n🎉 DEPLOYMENT AND TESTING COMPLETED SUCCESSFULLY!")
            print("\n🌐 Access URLs:")
            print(f"  📊 Dashboard: {self.dashboard_url}")
            print(f"  🔧 API: {self.base_url}")
            print(f"  📋 Health: {self.base_url}/health")
            print(f"  📈 Status: {self.base_url}/status")
            return 0
        else:
            print("\n⚠️ Some tests failed. Please check the report above.")
            return 1


def main():
    """Main deployment and testing function."""

    tester = TradingSystemTester()

    try:
        return tester.deploy_and_test()
    except KeyboardInterrupt:
        print("\n\n🛑 Deployment interrupted by user")
        return 130
    except Exception as e:
        print(f"\n❌ Deployment failed with error: {e}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
