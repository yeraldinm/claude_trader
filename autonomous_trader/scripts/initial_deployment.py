#!/usr/bin/env python3
"""Initial deployment script for the autonomous trading system."""

import asyncio
import logging
import sys
from pathlib import Path
import os

# Add the parent directory to Python path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from config.credentials import env_manager
from core.events import event_manager
from core.scheduler import trading_scheduler
from core.state_manager import state_manager
from ai.decision_engine import decision_engine
from ai.coding_agent import coding_agent
from trading.alpaca_client import alpaca_client
from trading.portfolio_manager import portfolio_manager
from trading.risk_manager import risk_manager
from data.data_manager import data_manager
from data.small_cap_screener import small_cap_screener

logger = logging.getLogger(__name__)


class SystemDeployer:
    """Handles initial deployment and system setup."""

    def __init__(self):
        self.components = []
        self.initialized = False

    async def deploy(self):
        """Deploy the complete trading system."""

        logger.info("=== Autonomous Trading System Deployment ===")

        try:
            # 1. Validate environment
            await self._validate_environment()

            # 2. Initialize core components
            await self._initialize_core_components()

            # 3. Initialize trading components
            await self._initialize_trading_components()

            # 4. Initialize data components
            await self._initialize_data_components()

            # 5. Initialize AI components
            await self._initialize_ai_components()

            # 6. Setup initial data
            await self._setup_initial_data()

            # 7. Start background services
            await self._start_background_services()

            self.initialized = True
            logger.info("=== System Deployment Completed Successfully ===")

            return True

        except Exception as e:
            logger.error(f"Deployment failed: {e}")
            await self._handle_deployment_error(e)
            return False

    async def _validate_environment(self):
        """Validate environment configuration."""

        logger.info("Validating environment configuration...")

        try:
            env_manager.validate_api_keys()

            # Test database connection
            from config.database import db_manager
            async with db_manager.async_engine.begin() as conn:
                await conn.execute("SELECT 1")

            logger.info("Environment validation completed")
            return True

        except Exception as e:
            logger.error(f"Environment validation failed: {e}")
            raise

    async def _initialize_core_components(self):
        """Initialize core system components."""

        logger.info("Initializing core components...")

        try:
            # Initialize database
            from config.database import db_manager
            from src.data.storage.models import Base

            async with db_manager.async_engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)

            # Initialize core services
            await event_manager.start()
            await state_manager.start()
            await trading_scheduler.start()

            self.components.extend(['event_manager', 'state_manager', 'trading_scheduler'])
            logger.info("Core components initialized")

        except Exception as e:
            logger.error(f"Core components initialization failed: {e}")
            raise

    async def _initialize_trading_components(self):
        """Initialize trading components."""

        logger.info("Initializing trading components...")

        try:
            await alpaca_client.initialize()
            await portfolio_manager.initialize()
            await risk_manager.initialize()

            self.components.extend(['alpaca_client', 'portfolio_manager', 'risk_manager'])
            logger.info("Trading components initialized")

        except Exception as e:
            logger.error(f"Trading components initialization failed: {e}")
            raise

    async def _initialize_data_components(self):
        """Initialize data components."""

        logger.info("Initializing data components...")

        try:
            # Get database session
            from config.database import db_manager
            async with db_manager.async_session_factory() as session:
                await data_manager.initialize(session)
                await small_cap_screener.initialize(session)

            self.components.extend(['data_manager', 'small_cap_screener'])
            logger.info("Data components initialized")

        except Exception as e:
            logger.error(f"Data components initialization failed: {e}")
            raise

    async def _initialize_ai_components(self):
        """Initialize AI components."""

        logger.info("Initializing AI components...")

        try:
            # AI components are initialized on demand
            self.components.extend(['decision_engine', 'coding_agent'])
            logger.info("AI components initialized")

        except Exception as e:
            logger.error(f"AI components initialization failed: {e}")
            raise

    async def _setup_initial_data(self):
        """Setup initial system data."""

        logger.info("Setting up initial data...")

        try:
            # Run initial screening
            candidates_found = await small_cap_screener.refresh_screening()

            # Update system state
            await state_manager.update_state(
                system_initialized=True,
                initial_screening_completed=True,
                screening_candidates_count=candidates_found
            )

            logger.info(f"Initial data setup completed: {candidates_found} candidates found")

        except Exception as e:
            logger.error(f"Initial data setup failed: {e}")
            raise

    async def _start_background_services(self):
        """Start background services."""

        logger.info("Starting background services...")

        try:
            # Background services are managed by the scheduler
            logger.info("Background services started")

        except Exception as e:
            logger.error(f"Background services startup failed: {e}")
            raise

    async def _handle_deployment_error(self, error: Exception):
        """Handle deployment errors."""

        logger.error(f"Deployment error occurred: {error}")

        # Publish error event
        await event_manager.publish(
            "system.deployment_failed",
            data={"error": str(error)},
            source="deployer"
        )

    async def stop(self):
        """Stop the deployed system."""

        logger.info("Stopping trading system...")

        try:
            # Stop components in reverse order
            components_to_stop = reversed(self.components)

            for component_name in components_to_stop:
                try:
                    if component_name == 'trading_scheduler':
                        await trading_scheduler.stop()
                    elif component_name == 'state_manager':
                        await state_manager.stop()
                    elif component_name == 'event_manager':
                        await event_manager.stop()

                    logger.info(f"Stopped component: {component_name}")

                except Exception as e:
                    logger.error(f"Error stopping component {component_name}: {e}")

            self.initialized = False
            logger.info("System stopped successfully")

        except Exception as e:
            logger.error(f"Error during system stop: {e}")


async def main():
    """Main deployment function."""

    # Setup logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler('logs/deployment.log'),
            logging.StreamHandler()
        ]
    )

    logger.info("Starting autonomous trading system deployment...")

    deployer = SystemDeployer()

    try:
        success = await deployer.deploy()

        if success:
            logger.info("Deployment completed successfully!")
            logger.info("\nNext steps:")
            logger.info("1. Access the dashboard at http://localhost:8050")
            logger.info("2. Monitor system status in the logs")
            logger.info("3. The system will start daily analysis automatically")
            logger.info("4. Check the database for initial screening results")

            # Keep the system running
            try:
                while deployer.initialized:
                    await asyncio.sleep(60)  # Check every minute
            except KeyboardInterrupt:
                logger.info("Received shutdown signal...")
                await deployer.stop()

        else:
            logger.error("Deployment failed!")
            sys.exit(1)

    except KeyboardInterrupt:
        logger.info("Deployment interrupted by user")
        await deployer.stop()
    except Exception as e:
        logger.error(f"Deployment crashed: {e}")
        await deployer.stop()
        sys.exit(1)


if __name__ == "__main__":
    # Check if .env file exists
    if not os.path.exists('.env'):
        logger.error("No .env file found!")
        logger.error("Please create a .env file with required API keys.")
        logger.error("See .env.example for the required format.")
        sys.exit(1)

    # Run deployment
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("System interrupted by user")
    except Exception as e:
        logger.error(f"System crashed: {e}")
        sys.exit(1)
