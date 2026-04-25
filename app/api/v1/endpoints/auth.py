"""
Auth Endpoints — login, logout, me
"""
from fastapi import APIRouter, HTTPException, status, Header
from pydantic import BaseModel
from typing import Optional
import requests
import logging

from app.services.auth_service import login, validate_token, logout, get_sid_for_token

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
ERPNEXT_SITE = "https://pberpdev.duckdns.org"


class LoginRequest(BaseModel):
    usr: str
    pwd: str


class LoginResponse(BaseModel):
    token: str
    username: str


class MeResponse(BaseModel):
    username: str
    full_name: str = ""
    home_page: str = ""


def require_auth(authorization: Optional[str] = Header(None)) -> dict:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing auth")
    parts = authorization.split(" ", 1)
    if len(parts) != 2 or parts[0].lower() != "bearer":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth format")
    token = parts[1]
    session = validate_token(token)
    if not session:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired session")
    return session


def get_erp_sid(authorization: Optional[str] = Header(None)) -> str:
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing auth")
    parts = authorization.split(" ", 1)
    if len(parts) != 2:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid auth format")
    sid = get_sid_for_token(parts[1])
    if not sid:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired")
    return sid


@router.post("/login", response_model=LoginResponse)
async def auth_login(body: LoginRequest):
    try:
        result = login(body.usr, body.pwd)
        return LoginResponse(token=result["token"], username=result["username"])
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))
    except requests.exceptions.RequestException as e:
        logger.error(f"ERPNext unreachable: {e}")
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Cannot reach ERPNext")


@router.post("/logout")
async def auth_logout(authorization: Optional[str] = Header(None)):
    if authorization:
        parts = authorization.split(" ", 1)
        if len(parts) == 2:
            logout(parts[1])
    return {"ok": True}


@router.get("/me", response_model=MeResponse)
async def auth_me(authorization: Optional[str] = Header(None)):
    session = require_auth(authorization)
    return MeResponse(
        username=session["username"],
        full_name=session.get("full_name", ""),
        home_page=session.get("home_page", ""),
    )
