"""Security middleware for the trading system API."""

import logging
import re
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
import jwt
import hashlib
import hmac
from urllib.parse import urlparse

import sys
from pathlib import Path

# Add parent directories to Python path
sys.path.insert(0, str(Path(__file__).parent.parent.parent.parent))

from config.settings import settings

logger = logging.getLogger(__name__)

security = HTTPBearer(auto_error=False)


class SecurityManager:
    """Security management for the trading system."""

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

        self.rate_limits: Dict[str, Dict[str, Any]] = {}
        self.blocked_ips: Dict[str, datetime] = {}

    async def check_suspicious_request(self, request: Request) -> bool:
        """Check if request contains suspicious patterns."""

        # Check blocked IPs
        client_ip = request.client.host if request.client else "unknown"
        if client_ip in self.blocked_ips:
            if datetime.now() < self.blocked_ips[client_ip]:
                logger.warning(f"Blocked IP {client_ip} attempted access")
                return True
            else:
                # Remove expired block
                del self.blocked_ips[client_ip]

        # Check request body size
        if len(await request.body()) > 1024 * 1024:  # 1MB limit
            logger.warning(f"Suspicious large request from {client_ip}")
            return True

        # Check suspicious patterns in URL and body
        url = str(request.url)
        body = (await request.body()).decode('utf-8', errors='ignore')

        for pattern in self.suspicious_patterns:
            if re.search(pattern, url, re.IGNORECASE) or re.search(pattern, body, re.IGNORECASE):
                logger.warning(f"Suspicious pattern detected from {client_ip}: {pattern}")
                await self._block_ip(client_ip, minutes=30)
                return True

        # Rate limiting check
        if await self._check_rate_limit(client_ip, request.url.path):
            logger.warning(f"Rate limit exceeded for {client_ip}")
            return True

        return False

    async def _block_ip(self, ip: str, minutes: int = 60):
        """Block an IP address for a specified time."""

        self.blocked_ips[ip] = datetime.now() + timedelta(minutes=minutes)
        logger.info(f"Blocked IP {ip} for {minutes} minutes")

    async def _check_rate_limit(self, ip: str, path: str) -> bool:
        """Check rate limiting for IP and path."""

        key = f"{ip}:{path}"
        now = datetime.now()

        if key not in self.rate_limits:
            self.rate_limits[key] = {"count": 1, "reset_time": now + timedelta(minutes=1)}
            return False

        limit_info = self.rate_limits[key]

        # Reset if time window passed
        if now > limit_info["reset_time"]:
            limit_info["count"] = 1
            limit_info["reset_time"] = now + timedelta(minutes=1)
            return False

        # Check limit (100 requests per minute for most paths)
        max_requests = 100
        if path.startswith("/api/dashboard"):
            max_requests = 1000  # Higher limit for dashboard

        if limit_info["count"] >= max_requests:
            return True

        limit_info["count"] += 1
        return False

    async def verify_api_key(self, credentials: HTTPAuthorizationCredentials = Depends(security)):
        """Verify API key for protected endpoints."""

        # For development, allow requests without credentials
        if settings.debug and not credentials:
            return "development"

        if not credentials:
            raise HTTPException(
                status_code=401,
                detail="API key required"
            )

        try:
            # Decode JWT token
            payload = jwt.decode(
                credentials.credentials,
                settings.jwt_secret_key,
                algorithms=[settings.jwt_algorithm]
            )

            user_id = payload.get("sub")
            if not user_id:
                raise HTTPException(status_code=401, detail="Invalid token")

            return user_id

        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")

    async def create_api_token(self, user_id: str, expires_hours: int = 24) -> str:
        """Create API token for user."""

        expiration = datetime.utcnow() + timedelta(hours=expires_hours)

        token = jwt.encode(
            {
                "sub": user_id,
                "exp": expiration,
                "iat": datetime.utcnow(),
                "type": "api_token"
            },
            settings.jwt_secret_key,
            algorithm=settings.jwt_algorithm
        )

        return token

    async def verify_webhook_signature(self, request: Request, signature: str) -> bool:
        """Verify webhook signature."""

        if settings.debug:
            return True  # Skip verification in development

        try:
            # Get request body
            body = await request.body()

            # Create expected signature
            expected_signature = hmac.new(
                settings.webhook_passphrase.encode(),
                body,
                hashlib.sha256
            ).hexdigest()

            return hmac.compare_digest(expected_signature, signature)

        except Exception as e:
            logger.error(f"Error verifying webhook signature: {e}")
            return False

    async def sanitize_input(self, data: str) -> str:
        """Sanitize user input to prevent injection attacks."""

        if not isinstance(data, str):
            return str(data)

        # Remove potentially dangerous characters
        sanitized = re.sub(r'[^\w\s\-_.]', '', data)

        # Limit length
        return sanitized[:1000]

    def get_security_report(self) -> Dict[str, Any]:
        """Get security status report."""

        now = datetime.now()

        return {
            "blocked_ips": len(self.blocked_ips),
            "active_rate_limits": len(self.rate_limits),
            "recent_blocks": [
                {"ip": ip, "expires": expiry.isoformat()}
                for ip, expiry in self.blocked_ips.items()
                if expiry > now
            ],
            "rate_limit_summary": {
                key: info["count"]
                for key, info in list(self.rate_limits.items())[-10:]  # Last 10
            },
            "timestamp": now.isoformat()
        }


# Global security manager instance
security_manager = SecurityManager()
