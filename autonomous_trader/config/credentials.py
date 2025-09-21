"""Secure credential management for the autonomous trading system."""

import os
import json
from typing import Optional, Dict, Any
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
import base64
from pydantic_settings import BaseSettings


class CredentialsConfig:
    """Credential management settings."""

    def __init__(self):
        self.encryption_key_file = "config/encryption_key.key"
        self.credentials_file = "config/credentials.json.enc"


class CredentialManager:
    """Secure credential storage and retrieval."""

    def __init__(self):
        self.config = CredentialsConfig()
        self._key = None
        self._cipher = None

    @property
    def key(self):
        """Get encryption key."""
        if self._key is None:
            self._key = self._load_or_create_key()
        return self._key

    @property
    def cipher(self):
        """Get Fernet cipher."""
        if self._cipher is None:
            self._cipher = Fernet(self.key)
        return self._cipher

    def _load_or_create_key(self) -> bytes:
        """Load existing key or create new one."""
        key_file = self.config.encryption_key_file

        if os.path.exists(key_file):
            with open(key_file, 'rb') as f:
                return f.read()
        else:
            # Generate new key
            key = Fernet.generate_key()
            os.makedirs(os.path.dirname(key_file), exist_ok=True)
            with open(key_file, 'wb') as f:
                f.write(key)
            return key

    def encrypt_credentials(self, credentials: Dict[str, Any]) -> None:
        """Encrypt and save credentials."""
        encrypted = self.cipher.encrypt(json.dumps(credentials).encode())

        os.makedirs(os.path.dirname(self.config.credentials_file), exist_ok=True)
        with open(self.config.credentials_file, 'wb') as f:
            f.write(encrypted)

    def decrypt_credentials(self) -> Dict[str, Any]:
        """Load and decrypt credentials."""
        if not os.path.exists(self.config.credentials_file):
            return {}

        with open(self.config.credentials_file, 'rb') as f:
            encrypted = f.read()

        decrypted = self.cipher.decrypt(encrypted)
        return json.loads(decrypted.decode())

    def get_credential(self, key: str, default: Any = None) -> Any:
        """Get a specific credential."""
        credentials = self.decrypt_credentials()
        return credentials.get(key, default)

    def set_credential(self, key: str, value: Any) -> None:
        """Set a specific credential."""
        credentials = self.decrypt_credentials()
        credentials[key] = value
        self.encrypt_credentials(credentials)

    def delete_credential(self, key: str) -> None:
        """Delete a specific credential."""
        credentials = self.decrypt_credentials()
        credentials.pop(key, None)
        self.encrypt_credentials(credentials)

    def clear_all_credentials(self) -> None:
        """Clear all stored credentials."""
        if os.path.exists(self.config.credentials_file):
            os.remove(self.config.credentials_file)


class EnvironmentCredentialManager:
    """Environment variable credential management."""

    @staticmethod
    def get_required_env_var(var_name: str, description: str = "") -> str:
        """Get required environment variable with validation."""
        value = os.getenv(var_name)
        if not value:
            raise ValueError(
                f"Required environment variable '{var_name}' is not set. "
                f"{description}"
            )
        return value

    @staticmethod
    def get_optional_env_var(var_name: str, default: Any = None) -> Any:
        """Get optional environment variable."""
        return os.getenv(var_name, default)

    @staticmethod
    def validate_api_keys():
        """Validate all required API keys are present."""
        required_keys = [
            ("ALPACA_API_KEY", "Alpaca trading API key"),
            ("ALPACA_SECRET_KEY", "Alpaca trading secret key"),
            ("ANTHROPIC_API_KEY", "Anthropic Claude API key"),
            ("ALPHA_VANTAGE_API_KEY", "Alpha Vantage API key"),
            ("WEBHOOK_PASSPHRASE", "Webhook security passphrase"),
            ("JWT_SECRET_KEY", "JWT secret key for authentication")
        ]

        missing_keys = []
        for key_name, description in required_keys:
            if not os.getenv(key_name):
                missing_keys.append(f"{key_name} ({description})")

        if missing_keys:
            raise ValueError(
                "Missing required environment variables:\n" +
                "\n".join(f"  - {key}" for key in missing_keys)
            )


# Global credential manager instance
credential_manager = CredentialManager()
env_manager = EnvironmentCredentialManager()
