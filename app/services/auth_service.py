"""
Auth Service — ERPNext session proxy + app token management
"""
import time
import secrets
import logging
import requests
from typing import Optional

logger = logging.getLogger(__name__)

TOKEN_EXPIRY_SECS = 7 * 24 * 3600  # 7 days
ERPNEXT_SITE = "https://pberpdev.duckdns.org"

_session_store: dict[str, dict] = {}


def _generate_token() -> str:
    return secrets.token_hex(32)


def login(username: str, password: str) -> dict:
    try:
        response = requests.post(
            f"{ERPNEXT_SITE}/api/method/login",
            json={"usr": username, "pwd": password},
            timeout=10,
            allow_redirects=False,
        )
    except requests.exceptions.RequestException as e:
        logger.error(f"ERPNext login failed: {e}")
        raise requests.exceptions.RequestException(f"Cannot reach ERPNext: {e}")

    if response.status_code not in (200, 417):
        raise ValueError(f"Login failed (status {response.status_code})")

    sid = response.cookies.get("sid")
    if not sid:
        raise ValueError("Invalid username or password")

    # Extract full_name and home_page from ERPNext response
    full_name = response.cookies.get("full_name") or ""
    home_page = ""
    try:
        json_data = response.json()
        home_page = json_data.get("home_page") or ""
        if not full_name:
            full_name = json_data.get("full_name") or ""
    except Exception:
        pass

    token = _generate_token()
    _session_store[token] = {
        "sid": sid,
        "username": username,
        "full_name": full_name,
        "home_page": home_page,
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
    return {
        "username": session["username"],
        "full_name": session.get("full_name", ""),
        "home_page": session.get("home_page", ""),
        "sid": session["sid"],
    }


def get_sid_for_token(token: str) -> Optional[str]:
    session = _session_store.get(token)
    if not session:
        return None
    if time.time() > session["expires_at"]:
        del _session_store[token]
        return None
    return session["sid"]


def logout(token: str):
    if token in _session_store:
        del _session_store[token]
