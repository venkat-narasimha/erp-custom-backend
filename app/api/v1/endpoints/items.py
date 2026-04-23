"""
GET /api/v1/items — List ERPNext items
GET /api/v1/items/{name} — Get single ERPNext item
"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import requests

router = APIRouter(prefix="/items", tags=["Items"])
ERPNEXT_SITE = "https://pberpDEV.duckdns.org"


def _get_frappe_sid():
    login_url = f"{ERPNEXT_SITE}/api/method/login"
    resp = requests.post(
        login_url,
        data={"usr": "Administrator", "pwd": "admin123"},
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        timeout=15,
    )
    for cookie in resp.cookies:
        if cookie.name == "sid":
            return cookie.value
    raise HTTPException(status_code=500, detail="Failed to get Frappe session cookie")


class ItemResponse(BaseModel):
    name: str
    item_name: Optional[str] = None
    item_group: Optional[str] = None
    stock_uom: Optional[str] = None
    disabled: Optional[int] = None


@router.get("")
def list_items(
    limit: int = 100,
    search: Optional[str] = None,
):
    """List ERPNext items with optional search."""
    sid = _get_frappe_sid()

    filters = []
    if search:
        filters.append(["Item", "name", "like", f"%{search}%"])

    params = {
        "fields": '["name","item_name","item_group","stock_uom","disabled"]',
        "limit": limit,
    }
    if filters:
        import json
        params["filters"] = json.dumps(filters)

    resp = requests.get(
        f"{ERPNEXT_SITE}/api/resource/Item",
        params=params,
        cookies={"sid": sid},
        timeout=15,
    )
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    data = resp.json()
    return {"success": True, "data": data.get("data", [])}


@router.get("/{name}")
def get_item(name: str):
    """Get a single ERPNext item by name."""
    sid = _get_frappe_sid()
    resp = requests.get(
        f"{ERPNEXT_SITE}/api/resource/Item/{name}",
        cookies={"sid": sid},
        timeout=15,
    )
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"Item not found: {name}")
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=resp.text)

    return {"success": True, "data": resp.json().get("data", {})}
