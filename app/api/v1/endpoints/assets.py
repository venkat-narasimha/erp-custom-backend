"""
GET /api/v1/assets — List all ERPNext assets (via Frappe REST API)
GET /api/v1/assets/{asset_name} — Get single asset detail
"""
from fastapi import APIRouter, HTTPException, Query
import requests
import json as json_lib

router = APIRouter(prefix="/assets", tags=["Assets"])

FRAPPE_SITE = "https://pberpDEV.duckdns.org"


def _get_frappe_sid():
    """Returns a fresh sid cookie by logging in to Frappe."""
    login_url = f"{FRAPPE_SITE}/api/method/login"
    resp = requests.post(login_url, json={"usr": "Administrator", "pwd": "admin123"}, timeout=15)
    data = resp.json()
    if "message" in data and data["message"] == "Logged In":
        for cookie in resp.cookies:
            if cookie.name == "sid":
                return cookie.value
    raise HTTPException(status_code=500, detail="Failed to get Frappe session cookie")


@router.get("")
def list_assets(
    status: str = Query(None, description="Filter by asset status"),
    search: str = Query(None, description="Search by asset name"),
    limit: int = Query(50, le=200),
    offset: int = Query(0),
):
    """List ERPNext assets with optional filters. Uses Frappe REST API."""
    sid = _get_frappe_sid()
    headers = {"Cookie": f"sid={sid}"}

    filters = []
    if status:
        filters.append(["Asset", "status", "=", status])
    if search:
        filters.append(["Asset", "asset_name", "like", f"%{search}%"])

    params = {
        "fields": '["name","asset_name","asset_category","status","location","purchase_date"]',
        "limit": limit,
        "offset": offset,
        "order_by": "modified desc",
    }
    if filters:
        params["filters"] = json_lib.dumps(filters)

    # /api/resource/Asset already has Asset in URL — do NOT pass doctype as param
    api_url = f"{FRAPPE_SITE}/api/resource/Asset"
    resp = requests.get(api_url, headers=headers, params=params, timeout=30)

    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Frappe API error: {resp.text}")

    data = resp.json()
    return {"data": data.get("data", []), "total": data.get("total", len(data.get("data", [])))}


@router.get("/{asset_name}")
def get_asset(asset_name: str):
    """Get a single asset by name."""
    sid = _get_frappe_sid()
    headers = {"Cookie": f"sid={sid}"}

    resp = requests.get(
        f"{FRAPPE_SITE}/api/resource/Asset/{asset_name}",
        headers=headers,
        timeout=15,
    )
    if resp.status_code == 404:
        raise HTTPException(status_code=404, detail=f"Asset '{asset_name}' not found")
    if resp.status_code != 200:
        raise HTTPException(status_code=resp.status_code, detail=f"Frappe API error: {resp.text}")

    return {"data": resp.json()["data"]}