"""Centralized security utilities — password hashing and field encryption.

Passwords: bcrypt with automatic salting.
Field encryption: Fernet symmetric encryption for PII stored in the database.
"""

import os
import base64
import secrets

import bcrypt
from cryptography.fernet import Fernet


# ---------------------------------------------------------------------------
# Encryption key management
# ---------------------------------------------------------------------------

def _get_or_create_encryption_key() -> bytes:
    """Get the Fernet encryption key from env. Auto-generates and persists
    to .env on first run if not set.

    To manually generate: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
    """
    key = os.environ.get("TCDP_ENCRYPTION_KEY")
    if not key:
        # Auto-generate and persist
        key = Fernet.generate_key().decode()
        os.environ["TCDP_ENCRYPTION_KEY"] = key
        env_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), ".env")
        # Append to .env file (create if it doesn't exist)
        with open(env_path, "a") as f:
            f.write(f"\nTCDP_ENCRYPTION_KEY={key}\n")
        print(f"[SECURITY] Generated and saved encryption key to .env")
    return key.encode()


def _get_fernet() -> Fernet:
    return Fernet(_get_or_create_encryption_key())


# ---------------------------------------------------------------------------
# Password hashing (bcrypt)
# ---------------------------------------------------------------------------

def hash_password(password: str) -> str:
    """Hash a password with bcrypt. Returns a string safe for DB storage."""
    salt = bcrypt.gensalt(rounds=12)
    hashed = bcrypt.hashpw(password.encode("utf-8"), salt)
    return hashed.decode("utf-8")


def verify_password(password: str, hashed: str) -> bool:
    """Verify a password against a bcrypt hash."""
    try:
        return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))
    except (ValueError, TypeError):
        return False


# ---------------------------------------------------------------------------
# Field-level encryption (Fernet / AES-128-CBC)
# ---------------------------------------------------------------------------

def encrypt_field(plaintext: str) -> str:
    """Encrypt a string field. Returns a base64-encoded ciphertext string."""
    if not plaintext:
        return plaintext
    f = _get_fernet()
    return f.encrypt(plaintext.encode("utf-8")).decode("utf-8")


def decrypt_field(ciphertext: str) -> str:
    """Decrypt an encrypted field back to plaintext."""
    if not ciphertext:
        return ciphertext
    try:
        f = _get_fernet()
        return f.decrypt(ciphertext.encode("utf-8")).decode("utf-8")
    except Exception:
        # If decryption fails (e.g., unencrypted legacy data), return as-is
        return ciphertext


# ---------------------------------------------------------------------------
# Session token generation
# ---------------------------------------------------------------------------

def generate_session_token() -> str:
    """Generate a cryptographically secure session token."""
    return secrets.token_urlsafe(32)
