"""
Auth Service — ERPNext session proxy + app token management
"""
import secrets
import time
from typing import Optional
import requests
from requests.exceptions import RequestException
import logging

logger = logging.getLogger(__name__)

_session_store: dict[str, dict] = {}
TOKEN_EXPIRY_SECS = 7 * 24 * 60 * 60
ERPNEXT_SITE = "https://pberpdev.duckdns.org"
LOGIN_URL = f"{ERPNEXT_SITE}/api/method/login"


def _generate_token() -> str:
    return secrets.token_hex(32)


def login(username: str, password: str) -> dict:
    if not username or not password:
        raise ValueError("Username and password required")

    try:
        response = requests.post(
            LOGIN_URL,
            json={"usr": username, "pwd": password},
            timeout=30,
            allow_redirects=False,
        )
    except RequestException as e:
        logger.error(f"ERPNext login failed: {e}")
        raise RequestException(f"Cannot reach ERPNext: {e}")

    if response.status_code not in (200, 417):
        raise ValueError(f"Login failed (status {response.status_code})")

    sid = response.cookies.get("sid")
    if not sid:
        raise ValueError("Invalid username or password")

    token = _generate_token()
    _session_store[token] = {
        "sid": sid,
        "username": username,
        "created_at": time.time(),
        "expires_at": time.time() + TOKEN_EXPIRY_SECS,
    }

    logger.info(f"Session created for user={username}")
    return {"token": token, "username": username}


def validate_token(token: str) -> Optional[dict]:
    if not token:
        return None
    session = _session_store.get(token)
    if not session:
        return None
    if time.time() > session["expires_at"]:
        del _session_store[token]
        return None
    return {"username": session["username"], "sid": session["sid"]}


def get_sid_for_token(token: str) -> Optional[str]:
    session = _session_store.get(token)
    if not session:
        return None
    if time.time() > session["expires_at"]:
        del _session_store[token]
        return None
    return session["sid"]


def logout(token: str) -> bool:
    if token in _session_store:
        del _session_store[token]
        return True
    return False
