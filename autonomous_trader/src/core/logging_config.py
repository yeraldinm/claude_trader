"""Logging configuration for the autonomous trading system."""

import logging
import logging.handlers
import sys
from pathlib import Path
from datetime import datetime
import structlog
import json
from typing import Dict, Any

from config.settings import settings


def setup_logging():
    """Setup comprehensive logging for the trading system."""

    # Create logs directory
    log_dir = Path("logs")
    log_dir.mkdir(exist_ok=True)

    # Configure standard Python logging
    logging_config = {
        "version": 1,
        "disable_existing_loggers": False,
        "formatters": {
            "detailed": {
                "format": "%(asctime)s - %(name)s - %(levelname)s - %(funcName)s:%(lineno)d - %(message)s"
            },
            "json": {
                "format": "%(asctime)s %(name)s %(levelname)s %(message)s",
                "class": "pythonjsonlogger.jsonlogger.JsonFormatter"
            },
            "simple": {
                "format": "%(levelname)s: %(message)s"
            }
        },
        "handlers": {
            "console": {
                "class": "logging.StreamHandler",
                "level": settings.log_level,
                "formatter": "simple",
                "stream": sys.stdout
            },
            "file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": log_dir / "trading_system.log",
                "maxBytes": 10*1024*1024,  # 10MB
                "backupCount": 5
            },
            "error_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "ERROR",
                "formatter": "detailed",
                "filename": log_dir / "trading_errors.log",
                "maxBytes": 10*1024*1024,  # 10MB
                "backupCount": 3
            },
            "audit_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "json",
                "filename": log_dir / "audit.log",
                "maxBytes": 50*1024*1024,  # 50MB
                "backupCount": 2
            },
            "performance_file": {
                "class": "logging.handlers.RotatingFileHandler",
                "level": "INFO",
                "formatter": "detailed",
                "filename": log_dir / "performance.log",
                "maxBytes": 20*1024*1024,  # 20MB
                "backupCount": 3
            }
        },
        "loggers": {
            "src": {
                "handlers": ["console", "file", "error_file"],
                "level": settings.log_level,
                "propagate": False
            },
            "src.core.security": {
                "handlers": ["console", "file", "error_file", "audit_file"],
                "level": "INFO",
                "propagate": False
            },
            "src.core.compliance": {
                "handlers": ["console", "file", "audit_file"],
                "level": "INFO",
                "propagate": False
            },
            "src.trading": {
                "handlers": ["console", "file", "error_file", "performance_file"],
                "level": settings.log_level,
                "propagate": False
            },
            "src.ai": {
                "handlers": ["console", "file", "performance_file"],
                "level": settings.log_level,
                "propagate": False
            },
            "uvicorn": {
                "handlers": ["console"],
                "level": "INFO",
                "propagate": False
            },
            "uvicorn.error": {
                "handlers": ["error_file"],
                "level": "INFO",
                "propagate": False
            }
        },
        "root": {
            "handlers": ["console", "file"],
            "level": settings.log_level
        }
    }

    # Apply configuration
    import logging.config
    logging.config.dictConfig(logging_config)

    # Setup structlog for structured logging
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.UnicodeDecoder(),
            structlog.processors.JSONRenderer()
        ],
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


class TradingSystemLogger:
    """Custom logger for trading system with structured logging."""

    def __init__(self, name: str):
        self.logger = structlog.get_logger(name)

    def info(self, message: str, **kwargs):
        """Log info message."""
        self.logger.info(message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Log warning message."""
        self.logger.warning(message, **kwargs)

    def error(self, message: str, **kwargs):
        """Log error message."""
        self.logger.error(message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Log critical message."""
        self.logger.critical(message, **kwargs)

    def debug(self, message: str, **kwargs):
        """Log debug message."""
        self.logger.debug(message, **kwargs)

    def trade_event(self, event_type: str, trade_data: Dict[str, Any]):
        """Log trading event."""
        self.logger.info(
            "Trade event",
            event_type=event_type,
            trade_data=trade_data,
            event_category="trading"
        )

    def ai_decision(self, symbol: str, decision: Dict[str, Any]):
        """Log AI decision."""
        self.logger.info(
            "AI decision made",
            symbol=symbol,
            decision=decision,
            event_category="ai"
        )

    def security_event(self, event_type: str, security_data: Dict[str, Any]):
        """Log security event."""
        self.logger.warning(
            "Security event",
            event_type=event_type,
            security_data=security_data,
            event_category="security"
        )

    def performance_metric(self, metric_name: str, value: Any, metadata: Dict[str, Any] = None):
        """Log performance metric."""
        log_data = {
            "metric_name": metric_name,
            "value": value,
            "event_category": "performance"
        }
        if metadata:
            log_data["metadata"] = metadata

        self.logger.info("Performance metric", **log_data)


class LogManager:
    """Manages logging operations and log analysis."""

    def __init__(self):
        self.log_dir = Path("logs")
        self.retention_days = 30

    def get_recent_logs(self, lines: int = 100, level: str = None) -> List[str]:
        """Get recent log entries."""

        log_file = self.log_dir / "trading_system.log"

        if not log_file.exists():
            return []

        try:
            with open(log_file, 'r') as f:
                all_lines = f.readlines()
                recent_lines = all_lines[-lines:]

                if level:
                    recent_lines = [line for line in recent_lines if level in line]

                return recent_lines

        except Exception as e:
            print(f"Error reading logs: {e}")
            return []

    def get_error_logs(self, hours: int = 24) -> List[str]:
        """Get error logs from the last N hours."""

        error_file = self.log_dir / "trading_errors.log"

        if not error_file.exists():
            return []

        cutoff_time = datetime.now() - timedelta(hours=hours)

        try:
            error_lines = []
            with open(error_file, 'r') as f:
                for line in f:
                    # Simple timestamp parsing (adjust based on your log format)
                    try:
                        parts = line.split(' - ')
                        if len(parts) > 0:
                            timestamp_str = parts[0]
                            timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S,%f')
                            if timestamp > cutoff_time:
                                error_lines.append(line.strip())
                    except ValueError:
                        continue

            return error_lines[-200:]  # Last 200 errors

        except Exception as e:
            print(f"Error reading error logs: {e}")
            return []

    def get_audit_logs(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get audit logs from the last N hours."""

        audit_file = self.log_dir / "audit.log"

        if not audit_file.exists():
            return []

        cutoff_time = datetime.now() - timedelta(hours=hours)

        try:
            audit_entries = []
            with open(audit_file, 'r') as f:
                for line in f:
                    try:
                        entry = json.loads(line.strip())
                        timestamp = datetime.fromisoformat(entry.get('timestamp', ''))
                        if timestamp > cutoff_time:
                            audit_entries.append(entry)
                    except (json.JSONDecodeError, ValueError):
                        continue

            return audit_entries[-100:]  # Last 100 audit entries

        except Exception as e:
            print(f"Error reading audit logs: {e}")
            return []

    def get_performance_logs(self, hours: int = 24) -> List[Dict[str, Any]]:
        """Get performance logs from the last N hours."""

        perf_file = self.log_dir / "performance.log"

        if not perf_file.exists():
            return []

        cutoff_time = datetime.now() - timedelta(hours=hours)

        try:
            perf_entries = []
            with open(perf_file, 'r') as f:
                for line in f:
                    try:
                        # Parse performance log entries
                        if 'Performance metric' in line:
                            parts = line.split(' - ')
                            if len(parts) >= 4:
                                timestamp_str = parts[0]
                                timestamp = datetime.strptime(timestamp_str, '%Y-%m-%d %H:%M:%S,%f')
                                if timestamp > cutoff_time:
                                    perf_entries.append(line.strip())
                    except ValueError:
                        continue

            return perf_entries[-200:]  # Last 200 performance entries

        except Exception as e:
            print(f"Error reading performance logs: {e}")
            return []

    def cleanup_old_logs(self):
        """Clean up old log files based on retention policy."""

        try:
            for log_file in self.log_dir.glob("*.log"):
                # Check file modification time
                if log_file.stat().st_mtime < (datetime.now() - timedelta(days=self.retention_days)).timestamp():
                    log_file.unlink()
                    print(f"Removed old log file: {log_file}")

        except Exception as e:
            print(f"Error cleaning up logs: {e}")

    def export_logs(self, log_type: str, filename: str):
        """Export logs to a file."""

        try:
            if log_type == "errors":
                logs = self.get_error_logs(hours=168)  # Last week
            elif log_type == "audit":
                logs = self.get_audit_logs(hours=168)  # Last week
            elif log_type == "performance":
                logs = self.get_performance_logs(hours=168)  # Last week
            else:
                logs = self.get_recent_logs(lines=1000)

            export_file = self.log_dir / filename
            with open(export_file, 'w') as f:
                if log_type == "audit":
                    json.dump(logs, f, indent=2)
                else:
                    f.writelines(logs)

            print(f"Logs exported to: {export_file}")
            return True

        except Exception as e:
            print(f"Error exporting logs: {e}")
            return False


# Global logger instances
system_logger = TradingSystemLogger("src.main")
trading_logger = TradingSystemLogger("src.trading")
ai_logger = TradingSystemLogger("src.ai")
security_logger = TradingSystemLogger("src.core.security")
compliance_logger = TradingSystemLogger("src.core.compliance")
log_manager = LogManager()
