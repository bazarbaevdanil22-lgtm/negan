import base64
import hashlib
import os

from cryptography.fernet import Fernet


def storage_cipher(explicit_key: str | None, purpose: bytes) -> Fernet:
    if explicit_key:
        return Fernet(explicit_key)
    seed = os.getenv("SUPPORT_STORAGE_SECRET")
    if not seed:
        raise ValueError("Missing storage secret")
    derived_key = hashlib.sha256(purpose + b"\0" + seed.encode()).digest()
    return Fernet(base64.urlsafe_b64encode(derived_key))
