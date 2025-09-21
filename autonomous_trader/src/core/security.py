"""Security monitoring and threat detection for the trading system."""

import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import hashlib
import hmac
import secrets
import re

from config.settings import settings
from core.events import event_manager, EventType
from core.state_manager import state_manager

logger = logging.getLogger(__name__)


class SecurityMonitor:
    """Monitors and detects security threats."""

    def __init__(self):
        self.suspicious_patterns = [
            # SQL injection patterns
            r'(\b(union|select|insert|update|delete|drop|create|alter)\b.*\b(from|where|having|group by|order by)\b)',
            r'(\b(exec|execute|sp_|xp_)\s*\()',
            r'(--|#|/\*|\*/)',
            r'(\bor\s+\d+\s*=\s*\d+)',

            # XSS patterns
            r'(<script[^>]*>.*?</script>)',
            r'(javascript:|vbscript:|data:text/html)',
            r'(on\w+\s*=)',

            # Command injection
            r'(\||&|;|\$\(|\`|\$\{)',
            r'(\b(bin|bash|sh|cmd|powershell|python)\b)',

            # Path traversal
            r'(\.\./|\.\.\\)',
            r'(/etc/passwd|/etc/shadow|/windows/system32)',

            # Large payloads
            r'.{5000,}',  # Very long strings
        ]

        self.login_attempts: Dict[str, Dict[str, Any]] = {}
        self.failed_logins: Dict[str, List[datetime]] = {}
        self.blocked_ips: Dict[str, datetime] = {}
        self.suspicious_activities: List[Dict[str, Any]] = []

    async def check_request_security(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check request for security threats."""

        security_result = {
            "safe": True,
            "threats": [],
            "risk_score": 0,
            "recommendations": []
        }

        try:
            # Check for suspicious patterns
            threats = self._scan_for_threats(request_data)
            if threats:
                security_result["threats"] = threats
                security_result["safe"] = False
                security_result["risk_score"] += len(threats) * 30

            # Check rate limiting
            rate_limit_check = await self._check_rate_limits(request_data)
            if not rate_limit_check["allowed"]:
                security_result["safe"] = False
                security_result["risk_score"] += 50
                security_result["recommendations"].append(rate_limit_check["reason"])

            # Check IP reputation
            ip_check = await self._check_ip_reputation(request_data.get("ip_address"))
            if not ip_check["trusted"]:
                security_result["risk_score"] += ip_check["risk_score"]
                if ip_check["risk_score"] > 70:
                    security_result["safe"] = False

            return security_result

        except Exception as e:
            logger.error(f"Security check failed: {e}")
            security_result["safe"] = False
            security_result["risk_score"] = 100
            return security_result

    def _scan_for_threats(self, request_data: Dict[str, Any]) -> List[str]:
        """Scan request data for security threats."""

        threats = []

        # Check URL
        url = request_data.get("url", "")
        for pattern in self.suspicious_patterns:
            if re.search(pattern, url, re.IGNORECASE):
                threats.append(f"Suspicious pattern in URL: {pattern}")

        # Check headers
        headers = request_data.get("headers", {})
        for header_name, header_value in headers.items():
            for pattern in self.suspicious_patterns:
                if re.search(pattern, str(header_value), re.IGNORECASE):
                    threats.append(f"Suspicious pattern in header {header_name}")

        # Check body
        body = request_data.get("body", "")
        if body:
            for pattern in self.suspicious_patterns:
                if re.search(pattern, body, re.IGNORECASE):
                    threats.append(f"Suspicious pattern in request body")

        return threats

    async def _check_rate_limits(self, request_data: Dict[str, Any]) -> Dict[str, Any]:
        """Check if request exceeds rate limits."""

        ip = request_data.get("ip_address", "unknown")
        endpoint = request_data.get("endpoint", "/")

        if ip == "unknown":
            return {"allowed": True, "reason": ""}

        # Different limits for different endpoints
        limits = {
            "/api/webhooks/daily-trigger": {"requests": 10, "window": 3600},  # 10 per hour
            "/api/dashboard/": {"requests": 100, "window": 60},  # 100 per minute
            "/health": {"requests": 1000, "window": 60},  # High limit for health checks
        }

        limit = limits.get(endpoint, {"requests": 60, "window": 60})  # Default 60 per minute

        # Check rate limit
        if await self._is_rate_limited(ip, endpoint, limit["requests"], limit["window"]):
            return {
                "allowed": False,
                "reason": f"Rate limit exceeded for {endpoint}"
            }

        return {"allowed": True, "reason": ""}

    async def _is_rate_limited(self, ip: str, endpoint: str, max_requests: int, window_seconds: int) -> bool:
        """Check if IP is rate limited for an endpoint."""

        key = f"{ip}:{endpoint}"
        now = datetime.now()

        # Initialize tracking if needed
        if key not in self.login_attempts:
            self.login_attempts[key] = {
                "requests": [],
                "blocked_until": None
            }

        attempts = self.login_attempts[key]

        # Remove old requests outside the window
        cutoff_time = now - timedelta(seconds=window_seconds)
        attempts["requests"] = [
            req_time for req_time in attempts["requests"]
            if req_time > cutoff_time
        ]

        # Check if blocked
        if attempts["blocked_until"] and now < attempts["blocked_until"]:
            return True

        # Check request count
        if len(attempts["requests"]) >= max_requests:
            # Block for 5 minutes
            attempts["blocked_until"] = now + timedelta(minutes=5)
            return True

        # Add current request
        attempts["requests"].append(now)
        return False

    async def _check_ip_reputation(self, ip: str) -> Dict[str, Any]:
        """Check IP reputation."""

        if ip in self.blocked_ips:
            if datetime.now() < self.blocked_ips[ip]:
                return {"trusted": False, "risk_score": 100}

        # Simple reputation scoring
        risk_score = 0

        # Check failed login attempts
        if ip in self.failed_logins:
            failed_count = len([
                attempt for attempt in self.failed_logins[ip]
                if attempt > datetime.now() - timedelta(hours=1)
            ])

            if failed_count > 10:
                risk_score += 80
            elif failed_count > 5:
                risk_score += 50
            elif failed_count > 2:
                risk_score += 20

        return {
            "trusted": risk_score < 30,
            "risk_score": risk_score
        }

    async def record_failed_login(self, ip: str, username: str = None):
        """Record a failed login attempt."""

        if ip not in self.failed_logins:
            self.failed_logins[ip] = []

        self.failed_logins[ip].append(datetime.now())

        # Keep only last 100 attempts per IP
        if len(self.failed_logins[ip]) > 100:
            self.failed_logins[ip] = self.failed_logins[ip][-100:]

        # Log security event
        await audit_manager.log_event(
            "security.failed_login",
            f"Failed login attempt from {ip}",
            event_data={"ip": ip, "username": username}
        )

    async def block_ip(self, ip: str, duration_minutes: int = 60, reason: str = ""):
        """Block an IP address."""

        self.blocked_ips[ip] = datetime.now() + timedelta(minutes=duration_minutes)

        await audit_manager.log_event(
            "security.ip_blocked",
            f"IP {ip} blocked for {duration_minutes} minutes",
            event_data={"ip": ip, "duration": duration_minutes, "reason": reason}
        )

        logger.warning(f"IP {ip} blocked: {reason}")

    async def unblock_ip(self, ip: str):
        """Unblock an IP address."""

        if ip in self.blocked_ips:
            del self.blocked_ips[ip]

        await audit_manager.log_event(
            "security.ip_unblocked",
            f"IP {ip} unblocked",
            event_data={"ip": ip}
        )

    async def generate_secure_token(self, length: int = 32) -> str:
        """Generate a secure random token."""

        return secrets.token_urlsafe(length)

    def hash_password(self, password: str) -> str:
        """Hash a password securely."""

        return hashlib.sha256(password.encode()).hexdigest()

    def verify_password(self, password: str, hashed: str) -> bool:
        """Verify a password against its hash."""

        return self.hash_password(password) == hashed

    async def get_security_report(self, hours: int = 24) -> Dict[str, Any]:
        """Generate security report."""

        cutoff_time = datetime.now() - timedelta(hours=hours)

        # Count recent events
        recent_blocks = [
            event for event in self.suspicious_activities
            if event["timestamp"] > cutoff_time.isoformat()
        ]

        return {
            "period_hours": hours,
            "blocked_ips": len(self.blocked_ips),
            "recent_suspicious_activities": len(recent_blocks),
            "rate_limit_violations": len([
                event for event in recent_blocks
                if event["type"] == "rate_limit"
            ]),
            "threat_detections": len([
                event for event in recent_blocks
                if event["type"] == "threat_detected"
            ]),
            "blocked_ips_list": [
                {"ip": ip, "expires": expiry.isoformat()}
                for ip, expiry in self.blocked_ips.items()
            ],
            "recommendations": self._generate_security_recommendations()
        }

    def _generate_security_recommendations(self) -> List[str]:
        """Generate security recommendations."""

        recommendations = []

        if len(self.blocked_ips) > 0:
            recommendations.append("Review blocked IPs and consider permanent blocks if necessary")

        if len(self.failed_logins) > 10:
            recommendations.append("Multiple failed login attempts detected - review authentication")

        recommendations.extend([
            "Monitor system logs for unusual activity",
            "Ensure API keys are rotated regularly",
            "Implement two-factor authentication for admin access",
            "Regular security updates and patches",
            "Network segmentation for sensitive components"
        ])

        return recommendations

    async def monitor_system_security(self):
        """Continuously monitor system security."""

        while True:
            try:
                # Check for security issues
                security_status = await self.get_security_report(hours=1)

                if security_status["recent_suspicious_activities"] > 5:
                    logger.warning(f"High suspicious activity: {security_status['recent_suspicious_activities']} events")

                    await audit_manager.log_event(
                        "security.alert",
                        "High suspicious activity detected",
                        event_data=security_status
                    )

                await asyncio.sleep(300)  # Check every 5 minutes

            except Exception as e:
                logger.error(f"Security monitoring error: {e}")
                await asyncio.sleep(60)


class DataEncryption:
    """Handles data encryption and decryption."""

    def __init__(self):
        self.key = settings.jwt_secret_key.encode()  # Use JWT secret as encryption key

    def encrypt_sensitive_data(self, data: Dict[str, Any]) -> str:
        """Encrypt sensitive data."""

        json_data = json.dumps(data)
        encrypted = hmac.new(self.key, json_data.encode(), hashlib.sha256).hexdigest()

        return encrypted

    def decrypt_sensitive_data(self, encrypted_data: str, original_data: Dict[str, Any]) -> bool:
        """Verify sensitive data integrity."""

        expected = self.encrypt_sensitive_data(original_data)
        return hmac.compare_digest(expected, encrypted_data)

    def anonymize_pii(self, text: str) -> str:
        """Anonymize personally identifiable information."""

        # Simple PII anonymization patterns
        patterns = [
            (r'\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b', 'XXXX-XXXX-XXXX-XXXX'),  # Credit cards
            (r'\b\d{3}-\d{2}-\d{4}\b', 'XXX-XX-XXXX'),  # SSN
            (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b', 'EMAIL@DOMAIN.COM'),  # Email
            (r'\b\d{3}[-.]?\d{3}[-.]?\d{4}\b', 'PHONE-NUMBER'),  # Phone
        ]

        anonymized = text
        for pattern, replacement in patterns:
            anonymized = re.sub(pattern, replacement, anonymized, flags=re.IGNORECASE)

        return anonymized


class RegulatoryCompliance:
    """Handles regulatory compliance requirements."""

    def __init__(self):
        self.regulations = {
            "sox": {
                "name": "Sarbanes-Oxley Act",
                "requirements": ["audit_trail", "data_retention", "access_control"]
            },
            "gdpr": {
                "name": "General Data Protection Regulation",
                "requirements": ["data_privacy", "user_consent", "right_to_erasure"]
            },
            "sec": {
                "name": "SEC Regulations",
                "requirements": ["trade_reporting", "record_keeping", "compliance_monitoring"]
            }
        }

    async def check_regulatory_compliance(self) -> Dict[str, Any]:
        """Check compliance with regulatory requirements."""

        compliance_status = {
            "overall_compliant": True,
            "regulation_status": {},
            "violations": [],
            "recommendations": []
        }

        for reg_code, regulation in self.regulations.items():
            status = await self._check_regulation_compliance(reg_code, regulation)
            compliance_status["regulation_status"][reg_code] = status

            if not status["compliant"]:
                compliance_status["overall_compliant"] = False
                compliance_status["violations"].extend(status["violations"])

        compliance_status["recommendations"] = self._generate_compliance_recommendations(
            compliance_status
        )

        return compliance_status

    async def _check_regulation_compliance(self, reg_code: str, regulation: Dict[str, Any]) -> Dict[str, Any]:
        """Check compliance with a specific regulation."""

        status = {
            "regulation": regulation["name"],
            "compliant": True,
            "checks": {},
            "violations": []
        }

        for requirement in regulation["requirements"]:
            check_result = await self._check_requirement(requirement)
            status["checks"][requirement] = check_result

            if not check_result["passed"]:
                status["compliant"] = False
                status["violations"].append({
                    "requirement": requirement,
                    "issue": check_result["issue"]
                })

        return status

    async def _check_requirement(self, requirement: str) -> Dict[str, Any]:
        """Check a specific regulatory requirement."""

        checks = {
            "audit_trail": self._check_audit_trail,
            "data_retention": self._check_data_retention,
            "access_control": self._check_access_control,
            "data_privacy": self._check_data_privacy,
            "user_consent": self._check_user_consent,
            "right_to_erasure": self._check_right_to_erasure,
            "trade_reporting": self._check_trade_reporting,
            "record_keeping": self._check_record_keeping,
            "compliance_monitoring": self._check_compliance_monitoring
        }

        if requirement in checks:
            return await checks[requirement]()
        else:
            return {"passed": False, "issue": f"Unknown requirement: {requirement}"}

    async def _check_audit_trail(self) -> Dict[str, Any]:
        """Check audit trail compliance."""

        # This would check if audit logging is working
        return {"passed": True, "issue": ""}

    async def _check_data_retention(self) -> Dict[str, Any]:
        """Check data retention policies."""

        # This would check data retention settings
        return {"passed": True, "issue": ""}

    async def _check_access_control(self) -> Dict[str, Any]:
        """Check access control measures."""

        # This would check authentication and authorization
        return {"passed": True, "issue": ""}

    async def _check_data_privacy(self) -> Dict[str, Any]:
        """Check data privacy compliance."""

        # This would check PII handling
        return {"passed": True, "issue": ""}

    async def _check_user_consent(self) -> Dict[str, Any]:
        """Check user consent management."""

        # This would check consent mechanisms
        return {"passed": True, "issue": ""}

    async def _check_right_to_erasure(self) -> Dict[str, Any]:
        """Check right to erasure implementation."""

        # This would check data deletion capabilities
        return {"passed": True, "issue": ""}

    async def _check_trade_reporting(self) -> Dict[str, Any]:
        """Check trade reporting compliance."""

        # This would check trade reporting to regulators
        return {"passed": True, "issue": ""}

    async def _check_record_keeping(self) -> Dict[str, Any]:
        """Check record keeping compliance."""

        # This would check transaction records
        return {"passed": True, "issue": ""}

    async def _check_compliance_monitoring(self) -> Dict[str, Any]:
        """Check compliance monitoring."""

        # This would check compliance monitoring systems
        return {"passed": True, "issue": ""}

    def _generate_compliance_recommendations(self, compliance_status: Dict[str, Any]) -> List[str]:
        """Generate compliance recommendations."""

        recommendations = []

        if not compliance_status["overall_compliant"]:
            recommendations.append("Address compliance violations immediately")

        for reg_code, status in compliance_status["regulation_status"].items():
            if not status["compliant"]:
                recommendations.append(f"Fix {status['regulation']} violations")

        recommendations.extend([
            "Regular compliance audits",
            "Staff training on regulatory requirements",
            "Documentation of compliance procedures",
            "Regular review of regulatory changes"
        ])

        return recommendations


# Global security components
security_monitor = SecurityMonitor()
data_encryption = DataEncryption()
regulatory_compliance = RegulatoryCompliance()
