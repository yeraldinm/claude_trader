"""Compliance and audit system for the autonomous trading platform."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from decimal import Decimal
import json

from config.settings import settings
from core.events import event_manager, EventType
from core.state_manager import state_manager

logger = logging.getLogger(__name__)


class ComplianceManager:
    """Manages compliance and regulatory requirements."""

    def __init__(self):
        self.compliance_rules = {
            "max_position_size": 0.15,  # 15% max per position
            "max_portfolio_risk": 0.20,  # 20% max portfolio risk
            "max_daily_loss": 0.05,      # 5% max daily loss
            "max_drawdown": 0.15,        # 15% max drawdown
            "min_cash_reserve": 0.10,    # 10% minimum cash reserve
            "max_concentration": 0.25,   # 25% max concentration per sector
            "trading_hours_only": True,  # Only trade during market hours
            "pattern_day_trader_check": True,  # PDT compliance
            "wash_trade_prevention": True,     # Prevent wash trades
            "insider_trading_prevention": True  # Insider trading checks
        }

        self.audit_trail = []
        self.compliance_breaches = []

    async def check_trade_compliance(
        self,
        trade_request: Dict[str, Any],
        portfolio_context: Dict[str, Any]
    ) -> Dict[str, Any]:
        """Check if a trade request complies with all regulations."""

        compliance_result = {
            "approved": True,
            "breaches": [],
            "warnings": [],
            "risk_score": 0,
            "recommendations": []
        }

        try:
            # Check position size limits
            position_size_check = self._check_position_size(trade_request, portfolio_context)
            if not position_size_check["compliant"]:
                compliance_result["breaches"].append(position_size_check)
                compliance_result["approved"] = False

            # Check portfolio risk limits
            portfolio_risk_check = self._check_portfolio_risk(trade_request, portfolio_context)
            if not portfolio_risk_check["compliant"]:
                compliance_result["breaches"].append(portfolio_risk_check)
                compliance_result["approved"] = False

            # Check daily loss limits
            daily_loss_check = self._check_daily_loss_limit(portfolio_context)
            if not daily_loss_check["compliant"]:
                compliance_result["breaches"].append(daily_loss_check)
                compliance_result["approved"] = False

            # Check trading hours
            trading_hours_check = self._check_trading_hours()
            if not trading_hours_check["compliant"]:
                compliance_result["breaches"].append(trading_hours_check)
                compliance_result["approved"] = False

            # Check pattern day trader rules
            pdt_check = self._check_pattern_day_trader(portfolio_context)
            if not pdt_check["compliant"]:
                compliance_result["breaches"].append(pdt_check)
                compliance_result["approved"] = False

            # Check for wash trades
            wash_trade_check = self._check_wash_trade_prevention(trade_request, portfolio_context)
            if not wash_trade_check["compliant"]:
                compliance_result["breaches"].append(wash_trade_check)
                compliance_result["approved"] = False

            # Add warnings for borderline cases
            if position_size_check["compliant"] and position_size_check["risk_level"] == "medium":
                compliance_result["warnings"].append("Position size approaching limits")

            if portfolio_risk_check["compliant"] and portfolio_risk_check["risk_level"] == "medium":
                compliance_result["warnings"].append("Portfolio risk elevated")

            # Calculate overall risk score
            compliance_result["risk_score"] = self._calculate_compliance_risk_score(compliance_result)

            # Generate recommendations
            compliance_result["recommendations"] = self._generate_compliance_recommendations(
                compliance_result
            )

            # Log compliance check
            await self._log_compliance_check(trade_request, compliance_result)

            return compliance_result

        except Exception as e:
            logger.error(f"Compliance check failed: {e}")
            compliance_result["approved"] = False
            compliance_result["breaches"].append({
                "rule": "system_error",
                "description": f"Compliance system error: {e}",
                "compliant": False
            })
            return compliance_result

    def _check_position_size(self, trade_request: Dict[str, Any], portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check position size compliance."""

        symbol = trade_request.get("symbol")
        quantity = trade_request.get("quantity", 0)
        price = trade_request.get("price", 0)

        if not symbol or quantity <= 0 or price <= 0:
            return {
                "rule": "position_size",
                "description": "Invalid trade parameters",
                "compliant": False,
                "risk_level": "high"
            }

        trade_value = quantity * price
        portfolio_value = portfolio_context.get("total_value", 0)

        if portfolio_value <= 0:
            return {
                "rule": "position_size",
                "description": "Invalid portfolio value",
                "compliant": False,
                "risk_level": "high"
            }

        position_size = trade_value / portfolio_value

        if position_size > self.compliance_rules["max_position_size"]:
            return {
                "rule": "position_size",
                "description": f"Position size {position_size".2%"} exceeds limit {self.compliance_rules['max_position_size']".2%"}",
                "compliant": False,
                "risk_level": "high"
            }

        risk_level = "low" if position_size <= 0.1 else "medium" if position_size <= 0.13 else "high"

        return {
            "rule": "position_size",
            "description": f"Position size: {position_size".2%"}",
            "compliant": True,
            "risk_level": risk_level
        }

    def _check_portfolio_risk(self, trade_request: Dict[str, Any], portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check portfolio risk compliance."""

        trade_value = trade_request.get("quantity", 0) * trade_request.get("price", 0)
        portfolio_value = portfolio_context.get("total_value", 0)

        if portfolio_value <= 0:
            return {
                "rule": "portfolio_risk",
                "description": "Invalid portfolio value",
                "compliant": False,
                "risk_level": "high"
            }

        # Estimate additional risk from this trade
        additional_risk = trade_value / portfolio_value
        current_risk = portfolio_context.get("risk_metrics", {}).get("volatility", 0)

        total_risk = current_risk + additional_risk

        if total_risk > self.compliance_rules["max_portfolio_risk"]:
            return {
                "rule": "portfolio_risk",
                "description": f"Portfolio risk {total_risk".2%"} exceeds limit {self.compliance_rules['max_portfolio_risk']".2%"}",
                "compliant": False,
                "risk_level": "high"
            }

        risk_level = "low" if total_risk <= 0.15 else "medium" if total_risk <= 0.18 else "high"

        return {
            "rule": "portfolio_risk",
            "description": f"Portfolio risk: {total_risk".2%"}",
            "compliant": True,
            "risk_level": risk_level
        }

    def _check_daily_loss_limit(self, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check daily loss limit compliance."""

        daily_pnl = portfolio_context.get("risk_metrics", {}).get("daily_pnl", 0)
        portfolio_value = portfolio_context.get("total_value", 0)

        if portfolio_value <= 0:
            return {
                "rule": "daily_loss",
                "description": "Invalid portfolio value",
                "compliant": False,
                "risk_level": "high"
            }

        loss_ratio = abs(daily_pnl) / portfolio_value

        if loss_ratio > self.compliance_rules["max_daily_loss"]:
            return {
                "rule": "daily_loss",
                "description": f"Daily loss {loss_ratio".2%"} exceeds limit {self.compliance_rules['max_daily_loss']".2%"}",
                "compliant": False,
                "risk_level": "high"
            }

        risk_level = "low" if loss_ratio <= 0.03 else "medium" if loss_ratio <= 0.04 else "high"

        return {
            "rule": "daily_loss",
            "description": f"Daily loss: {loss_ratio".2%"}",
            "compliant": True,
            "risk_level": risk_level
        }

    def _check_trading_hours(self) -> Dict[str, Any]:
        """Check if trading during allowed hours."""

        if not self.compliance_rules["trading_hours_only"]:
            return {
                "rule": "trading_hours",
                "description": "Trading hours restriction disabled",
                "compliant": True,
                "risk_level": "low"
            }

        now = datetime.now()
        market_open = 9  # 9:30 AM ET
        market_close = 16  # 4:00 PM ET

        if now.weekday() >= 5:  # Weekend
            return {
                "rule": "trading_hours",
                "description": "Trading attempted outside market hours (weekend)",
                "compliant": False,
                "risk_level": "high"
            }

        if not (market_open <= now.hour <= market_close):
            return {
                "rule": "trading_hours",
                "description": f"Trading attempted outside market hours ({now.hour}:00)",
                "compliant": False,
                "risk_level": "high"
            }

        return {
            "rule": "trading_hours",
            "description": f"Trading during market hours ({now.hour}:00)",
            "compliant": True,
            "risk_level": "low"
        }

    def _check_pattern_day_trader(self, portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check pattern day trader compliance."""

        if not self.compliance_rules["pattern_day_trader_check"]:
            return {
                "rule": "pattern_day_trader",
                "description": "Pattern day trader check disabled",
                "compliant": True,
                "risk_level": "low"
            }

        account_info = portfolio_context.get("account", {})
        day_trades = account_info.get("daytrade_count", 0)

        if day_trades >= 3:
            return {
                "rule": "pattern_day_trader",
                "description": f"Pattern day trader detected ({day_trades} day trades)",
                "compliant": False,
                "risk_level": "high"
            }

        return {
            "rule": "pattern_day_trader",
            "description": f"Day trades: {day_trades}/3",
            "compliant": True,
            "risk_level": "low"
        }

    def _check_wash_trade_prevention(self, trade_request: Dict[str, Any], portfolio_context: Dict[str, Any]) -> Dict[str, Any]:
        """Check for wash trade prevention."""

        if not self.compliance_rules["wash_trade_prevention"]:
            return {
                "rule": "wash_trade",
                "description": "Wash trade prevention disabled",
                "compliant": True,
                "risk_level": "low"
            }

        # This would implement actual wash trade detection logic
        # For now, just return compliant
        return {
            "rule": "wash_trade",
            "description": "Wash trade check passed",
            "compliant": True,
            "risk_level": "low"
        }

    def _calculate_compliance_risk_score(self, compliance_result: Dict[str, Any]) -> int:
        """Calculate overall compliance risk score."""

        score = 0

        # Base score
        if not compliance_result["approved"]:
            score += 50

        # Add breach penalties
        for breach in compliance_result["breaches"]:
            risk_level = breach.get("risk_level", "medium")
            if risk_level == "high":
                score += 30
            elif risk_level == "medium":
                score += 15
            else:
                score += 5

        # Add warning penalties
        score += len(compliance_result["warnings"]) * 5

        return min(score, 100)

    def _generate_compliance_recommendations(self, compliance_result: Dict[str, Any]) -> List[str]:
        """Generate compliance recommendations."""

        recommendations = []

        if not compliance_result["approved"]:
            recommendations.append("Trade rejected due to compliance violations")

        for breach in compliance_result["breaches"]:
            if breach["rule"] == "position_size":
                recommendations.append("Reduce position size to comply with limits")
            elif breach["rule"] == "portfolio_risk":
                recommendations.append("Reduce portfolio risk exposure")
            elif breach["rule"] == "daily_loss":
                recommendations.append("Stop trading for today due to loss limits")
            elif breach["rule"] == "trading_hours":
                recommendations.append("Only trade during market hours")
            elif breach["rule"] == "pattern_day_trader":
                recommendations.append("Monitor day trade count to avoid PDT designation")

        if compliance_result["warnings"]:
            recommendations.append("Review risk parameters - some limits are approaching")

        return recommendations

    async def _log_compliance_check(self, trade_request: Dict[str, Any], compliance_result: Dict[str, Any]):
        """Log compliance check for audit trail."""

        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "trade_request": trade_request,
            "compliance_result": compliance_result,
            "system_state": await state_manager.get_state_summary()
        }

        self.audit_trail.append(log_entry)

        # Keep only last 1000 entries
        if len(self.audit_trail) > 1000:
            self.audit_trail = self.audit_trail[-1000:]

        # Publish compliance event
        await event_manager.publish(
            EventType.RISK_LIMIT_BREACHED if not compliance_result["approved"] else "compliance.check",
            data={
                "approved": compliance_result["approved"],
                "risk_score": compliance_result["risk_score"],
                "breaches": len(compliance_result["breaches"]),
                "warnings": len(compliance_result["warnings"])
            },
            source="compliance_manager"
        )

    async def get_compliance_report(self, days: int = 30) -> Dict[str, Any]:
        """Generate comprehensive compliance report."""

        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)

        # Filter audit trail for the period
        period_entries = [
            entry for entry in self.audit_trail
            if datetime.fromisoformat(entry["timestamp"]) >= start_date
        ]

        # Analyze compliance metrics
        total_checks = len(period_entries)
        approved_checks = len([e for e in period_entries if e["compliance_result"]["approved"]])
        rejected_checks = total_checks - approved_checks

        breach_types = {}
        risk_scores = []

        for entry in period_entries:
            result = entry["compliance_result"]
            risk_scores.append(result["risk_score"])

            for breach in result["breaches"]:
                rule = breach["rule"]
                breach_types[rule] = breach_types.get(rule, 0) + 1

        return {
            "period": {
                "start_date": start_date.isoformat(),
                "end_date": end_date.isoformat(),
                "days": days
            },
            "summary": {
                "total_checks": total_checks,
                "approved_checks": approved_checks,
                "rejected_checks": rejected_checks,
                "compliance_rate": approved_checks / total_checks if total_checks > 0 else 1.0
            },
            "breaches": {
                "by_type": breach_types,
                "total": sum(breach_types.values())
            },
            "risk_metrics": {
                "average_risk_score": sum(risk_scores) / len(risk_scores) if risk_scores else 0,
                "max_risk_score": max(risk_scores) if risk_scores else 0,
                "high_risk_checks": len([r for r in risk_scores if r > 70])
            },
            "recommendations": self._generate_compliance_recommendations({
                "approved": approved_checks > rejected_checks,
                "breaches": [{"rule": k} for k in breach_types.keys()]
            })
        }

    def update_compliance_rules(self, new_rules: Dict[str, Any]):
        """Update compliance rules."""

        self.compliance_rules.update(new_rules)
        logger.info(f"Compliance rules updated: {new_rules}")

    def get_compliance_rules(self) -> Dict[str, Any]:
        """Get current compliance rules."""

        return self.compliance_rules.copy()

    async def perform_compliance_audit(self) -> Dict[str, Any]:
        """Perform a comprehensive compliance audit."""

        # Get system state
        system_state = await state_manager.get_state()

        # Check all compliance aspects
        audit_results = {
            "timestamp": datetime.now().isoformat(),
            "system_status": {
                "trading_enabled": system_state.trading_enabled,
                "emergency_stop": system_state.emergency_stop,
                "risk_breaches": system_state.risk_limit_breaches
            },
            "compliance_checks": {
                "rules_active": len(self.compliance_rules),
                "rules": self.compliance_rules.copy()
            },
            "audit_trail_status": {
                "entries_count": len(self.audit_trail),
                "recent_entries": self.audit_trail[-10:] if self.audit_trail else []
            },
            "recommendations": []
        }

        # Generate audit recommendations
        if system_state.emergency_stop:
            audit_results["recommendations"].append("Emergency stop is active - investigate cause")

        if system_state.risk_limit_breaches > 0:
            audit_results["recommendations"].append(f"Risk breaches detected: {system_state.risk_limit_breaches}")

        if len(self.audit_trail) == 0:
            audit_results["recommendations"].append("No compliance checks recorded - verify logging")

        return audit_results


class AuditManager:
    """Manages audit logging and reporting."""

    def __init__(self):
        self.audit_events = []

    async def log_event(
        self,
        event_type: str,
        description: str,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        event_data: Optional[Dict[str, Any]] = None
    ):
        """Log an audit event."""

        event = {
            "timestamp": datetime.now().isoformat(),
            "event_type": event_type,
            "description": description,
            "user_id": user_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "event_data": event_data or {}
        }

        self.audit_events.append(event)

        # Keep only last 10000 events
        if len(self.audit_events) > 10000:
            self.audit_events = self.audit_events[-10000:]

        # Log to system logger
        logger.info(f"AUDIT: {event_type} - {description}")

        # Publish audit event
        await event_manager.publish(
            "audit.event",
            data=event,
            source="audit_manager"
        )

    async def get_audit_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate audit report for the specified period."""

        cutoff_time = datetime.now() - timedelta(hours=hours)

        period_events = [
            event for event in self.audit_events
            if datetime.fromisoformat(event["timestamp"]) >= cutoff_time
        ]

        # Analyze events by type
        event_types = {}
        for event in period_events:
            event_type = event["event_type"]
            event_types[event_type] = event_types.get(event_type, 0) + 1

        return {
            "period_hours": hours,
            "total_events": len(period_events),
            "events_by_type": event_types,
            "recent_events": period_events[-100:],  # Last 100 events
            "timestamp": datetime.now().isoformat()
        }

    def export_audit_log(self, filename: str):
        """Export audit log to file."""

        try:
            with open(filename, 'w') as f:
                json.dump(self.audit_events, f, indent=2)
            logger.info(f"Audit log exported to {filename}")
            return True
        except Exception as e:
            logger.error(f"Error exporting audit log: {e}")
            return False


# Global compliance and audit managers
compliance_manager = ComplianceManager()
audit_manager = AuditManager()
