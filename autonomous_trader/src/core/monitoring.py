"""Monitoring and alerting system integration."""

import asyncio
import time
from datetime import datetime, timedelta
from typing import Dict, Any, List, Callable
import requests

from config.settings import settings
from core.logging_config import system_logger
from core.metrics import metrics_collector, health_checker, alert_manager


class MonitoringManager:
    """Manages monitoring, alerting, and system observability."""

    def __init__(self):
        self.notification_handlers = []
        self.monitoring_tasks = []
        self._stop_monitoring = False

        # Prometheus metrics endpoint
        self.prometheus_metrics = {}

    def start_monitoring(self):
        """Start the monitoring system."""

        if not self._stop_monitoring:
            return  # Already running

        self._stop_monitoring = False

        # Start background monitoring tasks
        self.monitoring_tasks = [
            asyncio.create_task(self._monitor_system_health()),
            asyncio.create_task(self._monitor_trading_performance()),
            asyncio.create_task(self._monitor_ai_performance()),
            asyncio.create_task(self._process_alerts()),
            asyncio.create_task(self._cleanup_old_data())
        ]

        system_logger.info("Monitoring system started")

    def stop_monitoring(self):
        """Stop the monitoring system."""

        self._stop_monitoring = True

        # Cancel all monitoring tasks
        for task in self.monitoring_tasks:
            task.cancel()

        self.monitoring_tasks.clear()
        system_logger.info("Monitoring system stopped")

    async def _monitor_system_health(self):
        """Monitor system health continuously."""

        while not self._stop_monitoring:
            try:
                # Run health checks
                health_report = await health_checker.check_health()

                # Update metrics
                metrics_collector.set_gauge(
                    "system_health_score",
                    100 if health_report["overall_status"] == "healthy" else 0
                )

                # Check for alerts
                await alert_manager.check_alerts({
                    "disk_usage": health_report["checks"].get("disk_space", {}).get("usage_percent", 0),
                    "memory_usage": health_report["checks"].get("memory", {}).get("usage_percent", 0),
                    "error_rate": 0,  # Would calculate from actual metrics
                    "trading_enabled": True,  # Would get from state
                    "ai_success_rate": 0.95  # Would calculate from actual metrics
                })

                await asyncio.sleep(60)  # Check every minute

            except Exception as e:
                system_logger.error(f"System health monitoring error: {e}")
                await asyncio.sleep(300)  # Wait 5 minutes on error

    async def _monitor_trading_performance(self):
        """Monitor trading performance continuously."""

        while not self._stop_monitoring:
            try:
                # Get trading metrics
                trading_metrics = metrics_collector.get_trading_metrics()

                # Update performance metrics
                if "performance" in trading_metrics:
                    perf = trading_metrics["performance"]

                    if "avg_latency" in perf:
                        metrics_collector.set_gauge("trading_avg_latency", perf["avg_latency"])

                    if "total_trades" in perf:
                        metrics_collector.set_gauge("trading_total_trades", perf["total_trades"])

                # Check for trading anomalies
                await self._check_trading_anomalies(trading_metrics)

                await asyncio.sleep(30)  # Check every 30 seconds

            except Exception as e:
                system_logger.error(f"Trading performance monitoring error: {e}")
                await asyncio.sleep(300)

    async def _monitor_ai_performance(self):
        """Monitor AI performance continuously."""

        while not self._stop_monitoring:
            try:
                # Get AI-related metrics
                ai_gauges = {
                    k: v for k, v in metrics_collector.gauges.items()
                    if k.startswith("ai")
                }

                # Update AI metrics
                for gauge_name, gauge_data in ai_gauges.items():
                    # This would update specific AI metrics in monitoring system

                await asyncio.sleep(45)  # Check every 45 seconds

            except Exception as e:
                system_logger.error(f"AI performance monitoring error: {e}")
                await asyncio.sleep(300)

    async def _process_alerts(self):
        """Process and send alerts."""

        while not self._stop_monitoring:
            try:
                # Get active alerts
                active_alerts = alert_manager.get_active_alerts()

                for alert in active_alerts:
                    await self._send_notification(alert)

                await asyncio.sleep(10)  # Process alerts every 10 seconds

            except Exception as e:
                system_logger.error(f"Alert processing error: {e}")
                await asyncio.sleep(60)

    async def _cleanup_old_data(self):
        """Clean up old monitoring data."""

        while not self._stop_monitoring:
            try:
                # Clean up old metrics (older than 24 hours)
                cutoff_time = datetime.now() - timedelta(hours=24)

                # Remove old gauge data
                to_remove = []
                for gauge_name, gauge_data in metrics_collector.gauges.items():
                    if gauge_data.get("timestamp") and gauge_data["timestamp"] < cutoff_time:
                        to_remove.append(gauge_name)

                for gauge_name in to_remove:
                    del metrics_collector.gauges[gauge_name]

                # Clean up old histogram data
                for histogram_name, histogram_data in metrics_collector.histograms.items():
                    histogram_data["values"] = [
                        v for v in histogram_data["values"]
                        if isinstance(v, (int, float))  # Keep recent values
                    ]

                await asyncio.sleep(3600)  # Clean up every hour

            except Exception as e:
                system_logger.error(f"Data cleanup error: {e}")
                await asyncio.sleep(3600)

    async def _check_trading_anomalies(self, trading_metrics: Dict[str, Any]):
        """Check for trading anomalies."""

        try:
            # Check for unusual trade volumes
            # This would analyze trading patterns for anomalies

            # Check for latency spikes
            if "performance" in trading_metrics:
                perf = trading_metrics["performance"]
                if "max_latency" in perf and perf["max_latency"] > 5.0:  # 5 second latency
                    system_logger.warning(f"High trading latency detected: {perf['max_latency']}s")

            # Check for error rate spikes
            # This would check error metrics

        except Exception as e:
            system_logger.error(f"Trading anomaly check error: {e}")

    async def _send_notification(self, alert: Dict[str, Any]):
        """Send notification for alert."""

        try:
            # Format notification
            notification = {
                "title": f"Trading System Alert: {alert['severity'].upper()}",
                "message": alert['message'],
                "alert_id": alert['id'],
                "timestamp": alert['timestamp'],
                "severity": alert['severity']
            }

            # Send to all registered handlers
            for handler in self.notification_handlers:
                try:
                    await handler(notification)
                except Exception as e:
                    system_logger.error(f"Notification handler error: {e}")

        except Exception as e:
            system_logger.error(f"Notification sending error: {e}")

    def register_notification_handler(self, handler: Callable):
        """Register a notification handler."""

        self.notification_handlers.append(handler)
        system_logger.info("Notification handler registered")

    def get_monitoring_status(self) -> Dict[str, Any]:
        """Get monitoring system status."""

        return {
            "monitoring_active": not self._stop_monitoring,
            "active_tasks": len(self.monitoring_tasks),
            "notification_handlers": len(self.notification_handlers),
            "metrics_count": {
                "counters": len(metrics_collector.counters),
                "gauges": len(metrics_collector.gauges),
                "histograms": len(metrics_collector.histograms)
            },
            "alerts": alert_manager.get_alert_summary(),
            "timestamp": datetime.now().isoformat()
        }

    def get_prometheus_metrics(self) -> str:
        """Get metrics in Prometheus format."""

        lines = []

        # Add header
        lines.append("# HELP trading_system_metrics Trading system metrics")
        lines.append("# TYPE trading_system_metrics gauge")
        lines.append(f"trading_system_up 1 {int(time.time())}")

        # Add gauge metrics
        for gauge_name, gauge_data in metrics_collector.gauges.items():
            value = gauge_data["value"]
            if isinstance(value, (int, float)):
                prometheus_name = gauge_name.replace("-", "_").replace(".", "_")
                lines.append(f"trading_{prometheus_name} {value} {int(time.time())}")

        # Add counter metrics
        for counter_name, counter_data in metrics_collector.counters.items():
            value = counter_data["value"]
            prometheus_name = counter_name.replace("-", "_").replace(".", "_")
            lines.append(f"trading_{prometheus_name}_total {value} {int(time.time())}")

        # Add histogram metrics
        for histogram_name, histogram_data in metrics_collector.histograms.items():
            values = histogram_data["values"]
            if values:
                prometheus_name = histogram_name.replace("-", "_").replace(".", "_")
                avg_value = sum(values) / len(values)
                lines.append(f"trading_{prometheus_name}_avg {avg_value} {int(time.time())}")
                lines.append(f"trading_{prometheus_name}_count {len(values)} {int(time.time())}")

        return "\n".join(lines) + "\n"


class NotificationHandlers:
    """Notification handlers for alerts."""

    @staticmethod
    async def console_notification(notification: Dict[str, Any]):
        """Send notification to console."""

        severity = notification.get("severity", "info")
        title = notification.get("title", "Alert")
        message = notification.get("message", "")

        if severity == "high":
            print(f"🚨 {title}")
            print(f"   {message}")
        elif severity == "medium":
            print(f"⚠️  {title}")
            print(f"   {message}")
        else:
            print(f"ℹ️  {title}")
            print(f"   {message}")

    @staticmethod
    async def log_notification(notification: Dict[str, Any]):
        """Send notification to system log."""

        severity = notification.get("severity", "info")
        message = f"{notification.get('title', 'Alert')}: {notification.get('message', '')}"

        if severity == "high":
            system_logger.critical(message)
        elif severity == "medium":
            system_logger.warning(message)
        else:
            system_logger.info(message)

    @staticmethod
    async def webhook_notification(notification: Dict[str, Any]):
        """Send notification to webhook endpoint."""

        try:
            # This would send to configured webhook URL
            # For now, just log
            system_logger.info(f"Webhook notification: {notification}")
        except Exception as e:
            system_logger.error(f"Webhook notification error: {e}")

    @staticmethod
    async def email_notification(notification: Dict[str, Any]):
        """Send notification via email."""

        try:
            # This would send email using configured SMTP
            # For now, just log
            system_logger.info(f"Email notification: {notification}")
        except Exception as e:
            system_logger.error(f"Email notification error: {e}")


# Global monitoring manager
monitoring_manager = MonitoringManager()

# Register default notification handlers
monitoring_manager.register_notification_handler(NotificationHandlers.console_notification)
monitoring_manager.register_notification_handler(NotificationHandlers.log_notification)
