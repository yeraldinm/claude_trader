"""Main entry point for the autonomous trading system."""

import asyncio
import logging
import signal
import sys
from pathlib import Path

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from config.settings import settings
from config.credentials import env_manager
from core.events import event_manager
from core.scheduler import trading_scheduler
from core.state_manager import state_manager

# Import other components (these will be created later)
# from ai.decision_engine import decision_engine
# from trading.alpaca_client import alpaca_client
# from api.webhooks import webhook_server
# from gui.dashboard import dashboard

logger = logging.getLogger(__name__)


class TradingSystem:
    """Main trading system controller."""

    def __init__(self):
        self._running = False
        self._shutdown_event = asyncio.Event()

    async def initialize(self):
        """Initialize all system components."""
        logger.info("Initializing autonomous trading system...")

        try:
            # Validate environment
            env_manager.validate_api_keys()

            # Initialize components
            await event_manager.start()
            await state_manager.start()
            await trading_scheduler.start()

            # Update system state
            await state_manager.update_state(is_running=True)

            logger.info("System initialization completed successfully")
            return True

        except Exception as e:
            logger.error(f"System initialization failed: {e}")
            await self._handle_error(e)
            return False

    async def start(self):
        """Start the trading system."""
        logger.info("Starting autonomous trading system...")

        if not await self.initialize():
            logger.error("Failed to initialize system, cannot start")
            return False

        self._running = True

        # Start main system loop
        try:
            await self._main_loop()
        except Exception as e:
            logger.error(f"System error in main loop: {e}")
            await self._handle_error(e)
        finally:
            await self.shutdown()

    async def _main_loop(self):
        """Main system loop."""
        logger.info("Trading system main loop started")

        while self._running and not self._shutdown_event.is_set():
            try:
                # Check system health periodically
                await self._health_check()

                # Check if emergency stop is needed
                if await self._check_emergency_stop():
                    break

                # Sleep for a short interval
                await asyncio.sleep(30)  # 30 seconds

            except asyncio.CancelledError:
                logger.info("Main loop cancelled, shutting down...")
                break
            except Exception as e:
                logger.error(f"Error in main loop: {e}")
                await state_manager.record_error(str(e))
                await asyncio.sleep(60)  # Wait before retrying

    async def _health_check(self):
        """Perform system health check."""
        try:
            health = state_manager.get_system_health()

            if not health["healthy"]:
                logger.warning(f"System health issues detected: {health}")

                # Record warning
                await state_manager.record_warning("System health check failed")

                # Check if we need emergency stop
                if health["error_count"] > 10:
                    await state_manager.set_emergency_stop(
                        True,
                        "Too many errors detected"
                    )

        except Exception as e:
            logger.error(f"Health check failed: {e}")

    async def _check_emergency_stop(self) -> bool:
        """Check if emergency stop conditions are met."""
        try:
            state = await state_manager.get_state()

            if state.should_trigger_emergency_stop():
                await state_manager.set_emergency_stop(
                    True,
                    "Automatic emergency stop triggered"
                )
                return True

            return False

        except Exception as e:
            logger.error(f"Emergency stop check failed: {e}")
            return False

    async def _handle_error(self, error: Exception):
        """Handle system errors."""
        logger.error(f"System error: {error}")
        await state_manager.record_error(str(error))

    async def shutdown(self):
        """Shutdown the trading system."""
        logger.info("Shutting down autonomous trading system...")

        self._running = False
        self._shutdown_event.set()

        try:
            # Stop all components
            await trading_scheduler.stop()
            await state_manager.stop()
            await event_manager.stop()

            # Update system state
            await state_manager.update_state(is_running=False)

            logger.info("System shutdown completed successfully")

        except Exception as e:
            logger.error(f"Error during shutdown: {e}")

        # Give tasks time to cleanup
        await asyncio.sleep(2)


def setup_logging():
    """Setup logging configuration."""
    log_level = getattr(logging, settings.log_level.upper(), logging.INFO)

    # Create logs directory if it doesn't exist
    import os
    os.makedirs(os.path.dirname(settings.log_file), exist_ok=True)

    # Configure logging
    logging.basicConfig(
        level=log_level,
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
        handlers=[
            logging.FileHandler(settings.log_file),
            logging.StreamHandler(sys.stdout)
        ]
    )

    # Set specific log levels for noisy libraries
    logging.getLogger('uvicorn').setLevel(logging.WARNING)
    logging.getLogger('fastapi').setLevel(logging.WARNING)
    logging.getLogger('sqlalchemy').setLevel(logging.WARNING)


def signal_handler(signum, frame):
    """Handle system signals."""
    logger.info(f"Received signal {signum}, initiating shutdown...")
    asyncio.create_task(trading_system.shutdown())


async def main():
    """Main application entry point."""
    global trading_system

    # Setup logging
    setup_logging()

    logger.info("=== Autonomous Trading System Starting ===")
    logger.info(f"Environment: {settings.environment}")
    logger.info(f"Debug mode: {settings.debug}")

    # Create trading system
    trading_system = TradingSystem()

    # Setup signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)

    try:
        # Start the system
        await trading_system.start()

    except KeyboardInterrupt:
        logger.info("Received keyboard interrupt, shutting down...")
        await trading_system.shutdown()
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        await trading_system.shutdown()
        sys.exit(1)

    logger.info("=== Autonomous Trading System Stopped ===")


if __name__ == "__main__":
    # Run the system
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("System interrupted by user")
    except Exception as e:
        logger.error(f"System crashed: {e}")
        sys.exit(1)
