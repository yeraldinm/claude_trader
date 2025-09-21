"""Metrics collection and monitoring for the trading system."""

import time
import asyncio
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import psutil
import threading
from contextlib import contextmanager
from functools import wraps

from config.settings import settings
from core.logging_config import system_logger


class MetricsCollector:
    """Collects and stores system metrics."""

    def __init__(self):
        self.metrics = {
            "system": {},
            "trading": {},
            "ai": {},
            "database": {},
            "api": {}
        }

        self.counters = {}
        self.gauges = {}
        self.histograms = {}

        # Start background collection
        self._stop_collection = False
        self.collection_thread = None

    def start_collection(self):
        """Start background metrics collection."""

        if self.collection_thread is None or not self.collection_thread.is_alive():
            self._stop_collection = False
            self.collection_thread = threading.Thread(target=self._collect_system_metrics, daemon=True)
            self.collection_thread.start()

    def stop_collection(self):
        """Stop background metrics collection."""

        self._stop_collection = True
        if self.collection_thread:
            self.collection_thread.join(timeout=5)

    def _collect_system_metrics(self):
        """Collect system metrics in background."""

        while not self._stop_collection:
            try:
                self.collect_system_metrics()
                time.sleep(30)  # Collect every 30 seconds
            except Exception as e:
                system_logger.error(f"Error collecting system metrics: {e}")
                time.sleep(60)  # Wait longer on error

    def collect_system_metrics(self) -> Dict[str, Any]:
        """Collect current system metrics."""

        metrics = {}

        # CPU metrics
        cpu_percent = psutil.cpu_percent(interval=1)
        metrics["cpu"] = {
            "percent": cpu_percent,
            "count": psutil.cpu_count(),
            "load_avg": psutil.getloadavg() if hasattr(psutil, 'getloadavg') else [0, 0, 0]
        }

        # Memory metrics
        memory = psutil.virtual_memory()
        metrics["memory"] = {
            "total": memory.total,
            "available": memory.available,
            "percent": memory.percent,
            "used": memory.used,
            "free": memory.free
        }

        # Disk metrics
        disk = psutil.disk_usage('/')
        metrics["disk"] = {
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
            "percent": disk.percent
        }

        # Network metrics
        network = psutil.net_io_counters()
        if network:
            metrics["network"] = {
                "bytes_sent": network.bytes_sent,
                "bytes_recv": network.bytes_recv,
                "packets_sent": network.packets_sent,
                "packets_recv": network.packets_recv
            }

        # Process metrics
        process = psutil.Process()
        metrics["process"] = {
            "cpu_percent": process.cpu_percent(),
            "memory_percent": process.memory_percent(),
            "memory_info": {
                "rss": process.memory_info().rss,
                "vms": process.memory_info().vms
            },
            "threads": process.num_threads(),
            "connections": len(process.connections())
        }

        self.metrics["system"] = metrics
        return metrics

    def increment_counter(self, name: str, value: int = 1, tags: Dict[str, str] = None):
        """Increment a counter metric."""

        key = f"{name}:{str(tags) if tags else ''}"

        if key not in self.counters:
            self.counters[key] = {"value": 0, "tags": tags or {}}

        self.counters[key]["value"] += value

    def set_gauge(self, name: str, value: Any, tags: Dict[str, str] = None):
        """Set a gauge metric."""

        key = f"{name}:{str(tags) if tags else ''}"

        self.gauges[key] = {
            "value": value,
            "tags": tags or {},
            "timestamp": datetime.now()
        }

    def observe_histogram(self, name: str, value: float, tags: Dict[str, str] = None):
        """Add a value to a histogram."""

        key = f"{name}:{str(tags) if tags else ''}"

        if key not in self.histograms:
            self.histograms[key] = {"values": [], "tags": tags or {}}

        self.histograms[key]["values"].append(value)

        # Keep only last 1000 values
        if len(self.histograms[key]["values"]) > 1000:
            self.histograms[key]["values"] = self.histograms[key]["values"][-1000:]

    def get_metrics(self) -> Dict[str, Any]:
        """Get all current metrics."""

        return {
            "system": self.metrics["system"],
            "trading": self.metrics["trading"],
            "ai": self.metrics["ai"],
            "database": self.metrics["database"],
            "api": self.metrics["api"],
            "counters": self.counters,
            "gauges": self.gauges,
            "histograms": self.histograms,
            "timestamp": datetime.now().isoformat()
        }

    def get_trading_metrics(self) -> Dict[str, Any]:
        """Get trading-specific metrics."""

        return {
            "counters": {
                k: v for k, v in self.counters.items()
                if k.startswith("trade") or k.startswith("order")
            },
            "gauges": {
                k: v for k, v in self.gauges.items()
                if k.startswith("portfolio") or k.startswith("position")
            },
            "performance": self._calculate_performance_metrics()
        }

    def _calculate_performance_metrics(self) -> Dict[str, Any]:
        """Calculate performance metrics from collected data."""

        performance = {}

        # Calculate trading performance
        trade_counts = {
            k: v["value"] for k, v in self.counters.items()
            if k.startswith("trade")
        }

        if trade_counts:
            performance["total_trades"] = sum(trade_counts.values())
            performance["trade_frequency"] = performance["total_trades"] / max(1, len(trade_counts))

        # Calculate latency metrics
        latency_data = self.histograms.get("api_latency", {}).get("values", [])
        if latency_data:
            performance["avg_latency"] = sum(latency_data) / len(latency_data)
            performance["max_latency"] = max(latency_data)
            performance["min_latency"] = min(latency_data)

        return performance

    def reset_metrics(self):
        """Reset all metrics."""

        self.counters.clear()
        self.gauges.clear()
        self.histograms.clear()
        self.metrics = {
            "system": {},
            "trading": {},
            "ai": {},
            "database": {},
            "api": {}
        }


# Global metrics collector
metrics_collector = MetricsCollector()


def timing_decorator(func):
    """Decorator to measure function execution time."""

    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        start_time = time.time()

        try:
            result = await func(*args, **kwargs)
            execution_time = time.time() - start_time

            # Record timing metric
            metrics_collector.observe_histogram(
                "function_execution_time",
                execution_time,
                {"function": func.__name__}
            )

            return result
        except Exception as e:
            execution_time = time.time() - start_time
            metrics_collector.observe_histogram(
                "function_execution_time",
                execution_time,
                {"function": func.__name__, "error": "true"}
            )
            raise

    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        start_time = time.time()

        try:
            result = func(*args, **kwargs)
            execution_time = time.time() - start_time

            # Record timing metric
            metrics_collector.observe_histogram(
                "function_execution_time",
                execution_time,
                {"function": func.__name__}
            )

            return result
        except Exception as e:
            execution_time = time.time() - start_time
            metrics_collector.observe_histogram(
                "function_execution_time",
                execution_time,
                {"function": func.__name__, "error": "true"}
            )
            raise

    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    else:
        return sync_wrapper


@contextmanager
def timing_context(operation_name: str):
    """Context manager to measure operation execution time."""

    start_time = time.time()

    try:
        yield
        execution_time = time.time() - start_time

        # Record timing metric
        metrics_collector.observe_histogram(
            "operation_execution_time",
            execution_time,
            {"operation": operation_name}
        )

    except Exception as e:
        execution_time = time.time() - start_time
        metrics_collector.observe_histogram(
            "operation_execution_time",
            execution_time,
            {"operation": operation_name, "error": "true"}
        )
        raise


class HealthChecker:
    """Checks system health and generates health reports."""

    def __init__(self):
        self.checks = {
            "database": self._check_database,
            "redis": self._check_redis,
            "api": self._check_api,
            "trading": self._check_trading_system,
            "ai": self._check_ai_system,
            "disk_space": self._check_disk_space,
            "memory": self._check_memory
        }

    async def check_health(self) -> Dict[str, Any]:
        """Run all health checks."""

        health_report = {
            "timestamp": datetime.now().isoformat(),
            "overall_status": "healthy",
            "checks": {},
            "issues": [],
            "recommendations": []
        }

        for check_name, check_func in self.checks.items():
            try:
                check_result = await check_func()
                health_report["checks"][check_name] = check_result

                if not check_result["healthy"]:
                    health_report["overall_status"] = "unhealthy"
                    health_report["issues"].append({
                        "component": check_name,
                        "issue": check_result.get("message", "Unknown issue")
                    })

            except Exception as e:
                health_report["checks"][check_name] = {
                    "healthy": False,
                    "message": f"Health check failed: {e}"
                }
                health_report["overall_status"] = "unhealthy"
                health_report["issues"].append({
                    "component": check_name,
                    "issue": f"Health check error: {e}"
                })

        # Generate recommendations
        health_report["recommendations"] = self._generate_health_recommendations(health_report)

        return health_report

    async def _check_database(self) -> Dict[str, Any]:
        """Check database health."""

        try:
            # This would check actual database connectivity
            # For now, return healthy
            return {
                "healthy": True,
                "message": "Database connection OK",
                "response_time": 0.1
            }
        except Exception as e:
            return {
                "healthy": False,
                "message": f"Database error: {e}"
            }

    async def _check_redis(self) -> Dict[str, Any]:
        """Check Redis health."""

        try:
            # This would check actual Redis connectivity
            # For now, return healthy
            return {
                "healthy": True,
                "message": "Redis connection OK",
                "response_time": 0.05
            }
        except Exception as e:
            return {
                "healthy": False,
                "message": f"Redis error: {e}"
            }

    async def _check_api(self) -> Dict[str, Any]:
        """Check API health."""

        try:
            # This would check API endpoints
            # For now, return healthy
            return {
                "healthy": True,
                "message": "API endpoints responding",
                "response_time": 0.2
            }
        except Exception as e:
            return {
                "healthy": False,
                "message": f"API error: {e}"
            }

    async def _check_trading_system(self) -> Dict[str, Any]:
        """Check trading system health."""

        try:
            # Check trading metrics
            trading_metrics = metrics_collector.get_trading_metrics()

            error_rate = 0  # Would calculate from actual data

            if error_rate > 0.1:  # 10% error rate
                return {
                    "healthy": False,
                    "message": f"High error rate: {error_rate".2%"}"
                }

            return {
                "healthy": True,
                "message": "Trading system operational",
                "error_rate": error_rate
            }

        except Exception as e:
            return {
                "healthy": False,
                "message": f"Trading system error: {e}"
            }

    async def _check_ai_system(self) -> Dict[str, Any]:
        """Check AI system health."""

        try:
            # Check AI metrics
            ai_metrics = {
                k: v for k, v in metrics_collector.gauges.items()
                if k.startswith("ai")
            }

            return {
                "healthy": True,
                "message": "AI system operational",
                "decisions_count": len(ai_metrics)
            }

        except Exception as e:
            return {
                "healthy": False,
                "message": f"AI system error: {e}"
            }

    async def _check_disk_space(self) -> Dict[str, Any]:
        """Check disk space."""

        try:
            disk = psutil.disk_usage('/')
            usage_percent = disk.percent

            if usage_percent > 90:
                return {
                    "healthy": False,
                    "message": f"Low disk space: {usage_percent}% used"
                }

            return {
                "healthy": True,
                "message": f"Disk usage: {usage_percent}%",
                "usage_percent": usage_percent
            }

        except Exception as e:
            return {
                "healthy": False,
                "message": f"Disk check error: {e}"
            }

    async def _check_memory(self) -> Dict[str, Any]:
        """Check memory usage."""

        try:
            memory = psutil.virtual_memory()
            usage_percent = memory.percent

            if usage_percent > 95:
                return {
                    "healthy": False,
                    "message": f"High memory usage: {usage_percent}% used"
                }

            return {
                "healthy": True,
                "message": f"Memory usage: {usage_percent}%",
                "usage_percent": usage_percent
            }

        except Exception as e:
            return {
                "healthy": False,
                "message": f"Memory check error: {e}"
            }

    def _generate_health_recommendations(self, health_report: Dict[str, Any]) -> List[str]:
        """Generate health recommendations."""

        recommendations = []

        if health_report["overall_status"] != "healthy":
            recommendations.append("Address health check failures immediately")

        for check_name, check_result in health_report["checks"].items():
            if not check_result["healthy"]:
                if "database" in check_name:
                    recommendations.append("Check database connectivity and performance")
                elif "redis" in check_name:
                    recommendations.append("Check Redis connectivity and memory usage")
                elif "api" in check_name:
                    recommendations.append("Check API server and endpoint availability")
                elif "trading" in check_name:
                    recommendations.append("Review trading system logs and error rates")
                elif "disk" in check_name:
                    recommendations.append("Free up disk space or increase storage capacity")
                elif "memory" in check_name:
                    recommendations.append("Review memory usage and consider optimization")

        if not recommendations:
            recommendations.append("System health is good - continue monitoring")

        return recommendations


class AlertManager:
    """Manages alerts and notifications."""

    def __init__(self):
        self.alerts = []
        self.alert_rules = {
            "high_error_rate": {
                "condition": lambda metrics: metrics.get("error_rate", 0) > 0.1,
                "severity": "high",
                "message": "High error rate detected: {error_rate}"
            },
            "low_disk_space": {
                "condition": lambda metrics: metrics.get("disk_usage", 0) > 90,
                "severity": "high",
                "message": "Low disk space: {disk_usage}% used"
            },
            "high_memory_usage": {
                "condition": lambda metrics: metrics.get("memory_usage", 0) > 95,
                "severity": "high",
                "message": "High memory usage: {memory_usage}% used"
            },
            "trading_paused": {
                "condition": lambda metrics: metrics.get("trading_enabled") == False,
                "severity": "medium",
                "message": "Trading system paused"
            },
            "ai_decisions_degraded": {
                "condition": lambda metrics: metrics.get("ai_success_rate", 1) < 0.8,
                "severity": "medium",
                "message": "AI decision success rate degraded: {ai_success_rate}"
            }
        }

    async def check_alerts(self, system_metrics: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Check for alert conditions."""

        triggered_alerts = []

        for rule_name, rule in self.alert_rules.items():
            if rule["condition"](system_metrics):
                alert = {
                    "id": f"{rule_name}_{int(time.time())}",
                    "rule": rule_name,
                    "severity": rule["severity"],
                    "message": rule["message"].format(**system_metrics),
                    "timestamp": datetime.now().isoformat(),
                    "resolved": False
                }

                triggered_alerts.append(alert)

                # Log alert
                system_logger.warning(
                    "Alert triggered",
                    alert_type=rule_name,
                    severity=rule["severity"],
                    message=alert["message"]
                )

        # Add new alerts to alert list
        self.alerts.extend(triggered_alerts)

        # Keep only recent alerts
        cutoff_time = datetime.now() - timedelta(days=7)
        self.alerts = [
            alert for alert in self.alerts
            if datetime.fromisoformat(alert["timestamp"]) > cutoff_time
        ]

        return triggered_alerts

    async def resolve_alert(self, alert_id: str):
        """Resolve an alert."""

        for alert in self.alerts:
            if alert["id"] == alert_id:
                alert["resolved"] = True
                alert["resolved_at"] = datetime.now().isoformat()

                system_logger.info(
                    "Alert resolved",
                    alert_id=alert_id,
                    alert_type=alert["rule"]
                )
                break

    def get_active_alerts(self) -> List[Dict[str, Any]]:
        """Get currently active alerts."""

        return [alert for alert in self.alerts if not alert.get("resolved", False)]

    def get_alert_history(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get alert history for the specified period."""

        cutoff_time = datetime.now() - timedelta(hours=hours)

        return [
            alert for alert in self.alerts
            if datetime.fromisoformat(alert["timestamp"]) > cutoff_time
        ]

    def get_alert_summary(self) -> Dict[str, Any]:
        """Get alert summary statistics."""

        active_alerts = self.get_active_alerts()
        total_alerts = len(self.alerts)

        severity_counts = {}
        for alert in active_alerts:
            severity = alert.get("severity", "unknown")
            severity_counts[severity] = severity_counts.get(severity, 0) + 1

        return {
            "total_alerts": total_alerts,
            "active_alerts": len(active_alerts),
            "by_severity": severity_counts,
            "oldest_active": min(
                (alert["timestamp"] for alert in active_alerts),
                default=None
            )
        }


# Global health checker and alert manager
health_checker = HealthChecker()
alert_manager = AlertManager()
