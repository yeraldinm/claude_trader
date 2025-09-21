"""Job scheduler for autonomous trading operations."""

import asyncio
import logging
from datetime import datetime, time, timedelta
from typing import Dict, Any, Callable, Optional, List
from dataclasses import dataclass, field
import pytz
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.jobstores.sqlalchemy import SQLAlchemyJobStore
from apscheduler.executors.asyncio import AsyncIOExecutor
from apscheduler.triggers.cron import CronTrigger
from apscheduler.triggers.date import DateTrigger

from config.settings import settings
from .events import event_manager, EventType

logger = logging.getLogger(__name__)


@dataclass
class ScheduledJob:
    """Scheduled job configuration."""

    id: str
    name: str
    func: Callable
    trigger: str  # cron expression or 'daily', 'weekly', etc.
    trigger_args: Dict[str, Any] = field(default_factory=dict)
    enabled: bool = True
    timezone: str = "America/New_York"
    max_instances: int = 1
    coalesce: bool = True
    misfire_grace_time: int = 60
    kwargs: Dict[str, Any] = field(default_factory=dict)


class TradingScheduler:
    """Scheduler for trading system operations."""

    def __init__(self):
        self.scheduler = None
        self._jobs: Dict[str, ScheduledJob] = {}
        self._is_running = False
        self._market_hours_eastern = pytz.timezone('America/New_York')

    def _get_market_timezone(self):
        """Get the market timezone."""
        return self._market_hours_eastern

    def _create_scheduler(self):
        """Create APScheduler instance."""
        jobstores = {
            'default': SQLAlchemyJobStore(url=settings.database_url)
        }

        executors = {
            'default': AsyncIOExecutor()
        }

        job_defaults = {
            'coalesce': True,
            'max_instances': 1,
            'misfire_grace_time': 60
        }

        scheduler = AsyncIOScheduler(
            jobstores=jobstores,
            executors=executors,
            job_defaults=job_defaults,
            timezone=self._get_market_timezone()
        )

        return scheduler

    def add_job(self, job: ScheduledJob) -> None:
        """Add a scheduled job."""
        if not job.enabled:
            logger.info(f"Job {job.name} is disabled, skipping")
            return

        self._jobs[job.id] = job
        logger.info(f"Added job: {job.name} ({job.id})")

    def remove_job(self, job_id: str) -> bool:
        """Remove a scheduled job."""
        if job_id in self._jobs:
            del self._jobs[job_id]
            if self.scheduler and self.scheduler.running:
                self.scheduler.remove_job(job_id)
            logger.info(f"Removed job: {job_id}")
            return True
        return False

    def enable_job(self, job_id: str) -> bool:
        """Enable a scheduled job."""
        if job_id in self._jobs:
            self._jobs[job_id].enabled = True
            logger.info(f"Enabled job: {job_id}")
            return True
        return False

    def disable_job(self, job_id: str) -> bool:
        """Disable a scheduled job."""
        if job_id in self._jobs:
            self._jobs[job_id].enabled = False
            if self.scheduler and self.scheduler.running:
                self.scheduler.remove_job(job_id)
            logger.info(f"Disabled job: {job_id}")
            return True
        return False

    def setup_default_jobs(self):
        """Set up default trading system jobs."""
        jobs = [
            ScheduledJob(
                id="daily_market_analysis",
                name="Daily Market Analysis",
                func=self._daily_market_analysis,
                trigger="cron",
                trigger_args={
                    "day_of_week": "mon-fri",
                    "hour": 8,
                    "minute": 0
                },
                kwargs={}
            ),
            ScheduledJob(
                id="portfolio_rebalance",
                name="Portfolio Rebalancing",
                func=self._portfolio_rebalance,
                trigger="cron",
                trigger_args={
                    "day_of_week": "mon-fri",
                    "hour": 10,
                    "minute": 0
                },
                kwargs={}
            ),
            ScheduledJob(
                id="risk_assessment",
                name="Risk Assessment Check",
                func=self._risk_assessment,
                trigger="cron",
                trigger_args={
                    "day_of_week": "mon-fri",
                    "hour": 14,
                    "minute": 0
                },
                kwargs={}
            ),
            ScheduledJob(
                id="end_of_day_reporting",
                name="End of Day Reporting",
                func=self._end_of_day_reporting,
                trigger="cron",
                trigger_args={
                    "day_of_week": "mon-fri",
                    "hour": 17,
                    "minute": 0
                },
                kwargs={}
            ),
            ScheduledJob(
                id="database_backup",
                name="Database Backup",
                func=self._database_backup,
                trigger="cron",
                trigger_args={
                    "hour": 2,
                    "minute": 0
                },
                kwargs={}
            ),
            ScheduledJob(
                id="market_data_cleanup",
                name="Market Data Cleanup",
                func=self._market_data_cleanup,
                trigger="cron",
                trigger_args={
                    "day_of_week": "sun",
                    "hour": 3,
                    "minute": 0
                },
                kwargs={}
            )
        ]

        for job in jobs:
            self.add_job(job)

    async def _daily_market_analysis(self):
        """Execute daily market analysis."""
        logger.info("Starting daily market analysis")
        await event_manager.publish(
            EventType.SCREENING_COMPLETED,
            data={"message": "Daily market analysis started"},
            source="scheduler"
        )

        # This will trigger the AI analysis workflow
        # Implementation details in the trading layer

    async def _portfolio_rebalance(self):
        """Execute portfolio rebalancing."""
        logger.info("Starting portfolio rebalancing")
        await event_manager.publish(
            EventType.PORTFOLIO_REBALANCED,
            data={"message": "Portfolio rebalancing started"},
            source="scheduler"
        )

    async def _risk_assessment(self):
        """Execute risk assessment check."""
        logger.info("Starting risk assessment")
        await event_manager.publish(
            EventType.RISK_LIMIT_BREACHED,
            data={"message": "Risk assessment check started"},
            source="scheduler"
        )

    async def _end_of_day_reporting(self):
        """Execute end of day reporting."""
        logger.info("Starting end of day reporting")
        await event_manager.publish(
            EventType.SYSTEM_SHUTDOWN,
            data={"message": "End of day reporting started"},
            source="scheduler"
        )

    async def _database_backup(self):
        """Execute database backup."""
        logger.info("Starting database backup")
        await event_manager.publish(
            EventType.DATABASE_BACKUP,
            data={"message": "Database backup started"},
            source="scheduler"
        )

    async def _market_data_cleanup(self):
        """Clean up old market data."""
        logger.info("Starting market data cleanup")
        # Clean up market data older than 1 year
        # Implementation details in data layer

    async def start(self):
        """Start the scheduler."""
        if self._is_running:
            logger.warning("Scheduler is already running")
            return

        self.scheduler = self._create_scheduler()
        self.setup_default_jobs()

        # Add all enabled jobs to scheduler
        for job in self._jobs.values():
            if job.enabled:
                self.scheduler.add_job(
                    job.func,
                    job.trigger,
                    id=job.id,
                    **job.trigger_args,
                    **job.kwargs
                )

        self.scheduler.start()
        self._is_running = True
        logger.info("Trading scheduler started")

        await event_manager.publish(
            EventType.SYSTEM_STARTUP,
            data={"message": "Trading system started"},
            source="scheduler"
        )

    async def stop(self):
        """Stop the scheduler."""
        if not self._is_running:
            logger.warning("Scheduler is not running")
            return

        if self.scheduler:
            self.scheduler.shutdown()
            self.scheduler = None

        self._is_running = False
        logger.info("Trading scheduler stopped")

        await event_manager.publish(
            EventType.SYSTEM_SHUTDOWN,
            data={"message": "Trading system stopped"},
            source="scheduler"
        )

    async def pause(self):
        """Pause the scheduler."""
        if self.scheduler and self._is_running:
            self.scheduler.pause()
            logger.info("Trading scheduler paused")

    async def resume(self):
        """Resume the scheduler."""
        if self.scheduler and self._is_running:
            self.scheduler.resume()
            logger.info("Trading scheduler resumed")

    def get_job_status(self) -> Dict[str, Any]:
        """Get scheduler status."""
        if not self.scheduler:
            return {"status": "stopped", "jobs": {}}

        jobs = {}
        for job in self.scheduler.get_jobs():
            jobs[job.id] = {
                "name": job.name,
                "next_run_time": job.next_run_time,
                "trigger": str(job.trigger)
            }

        return {
            "status": "running" if self.scheduler.running else "paused",
            "jobs": jobs,
            "next_run": self.scheduler.get_jobs()[0].next_run_time if self.scheduler.get_jobs() else None
        }

    async def trigger_job(self, job_id: str):
        """Manually trigger a job."""
        if job_id in self._jobs:
            job = self._jobs[job_id]
            if job.enabled:
                await job.func()
                logger.info(f"Manually triggered job: {job.name}")
            else:
                logger.warning(f"Job {job.name} is disabled")
        else:
            logger.error(f"Job {job_id} not found")


# Global scheduler instance
trading_scheduler = TradingScheduler()
