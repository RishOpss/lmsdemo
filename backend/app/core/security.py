import base64
import hashlib
import hmac
import os

def hash_password(password: str) -> str:
    """Hash a password for storing."""
    salt = os.urandom(16)
    hashed_password = hashlib.pbkdf2_hmac(
        'sha256',
        password.encode('utf-8'),
        salt,
        100000
    )
    return base64.b64encode(salt + hashed_password).decode('utf-8')