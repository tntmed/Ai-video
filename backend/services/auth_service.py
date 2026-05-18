import os
import secrets
from datetime import datetime, timedelta, timezone

import jwt

JWT_SECRET = os.getenv("JWT_SECRET", "change-me-in-production")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_HOURS = int(os.getenv("JWT_EXPIRE_HOURS", "24"))


def _load_users() -> dict[str, str]:
    """Load users from AUTH_USERS (user:pass,user:pass) and legacy AUTH_USERNAME/PASSWORD."""
    users: dict[str, str] = {}

    legacy_user = os.getenv("AUTH_USERNAME", "").strip()
    legacy_pass = os.getenv("AUTH_PASSWORD", "")
    if legacy_user and legacy_pass:
        users[legacy_user] = legacy_pass

    raw = os.getenv("AUTH_USERS", "")
    for pair in raw.split(","):
        pair = pair.strip()
        if not pair or ":" not in pair:
            continue
        username, password = pair.split(":", 1)
        username = username.strip()
        if username:
            users[username] = password

    return users


def verify_credentials(username: str, password: str) -> bool:
    users = _load_users()
    stored = users.get(username)
    if stored is None:
        return False
    return secrets.compare_digest(password, stored)


def create_access_token(username: str) -> str:
    expire = datetime.now(timezone.utc) + timedelta(hours=JWT_EXPIRE_HOURS)
    payload = {"sub": username, "exp": expire}
    return jwt.encode(payload, JWT_SECRET, algorithm=JWT_ALGORITHM)


def decode_token(token: str) -> dict:
    return jwt.decode(token, JWT_SECRET, algorithms=[JWT_ALGORITHM])
