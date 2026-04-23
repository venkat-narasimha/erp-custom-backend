"""
GET /api/v1/asset-groups/{id}/assets — Get linked assets for an asset group
PUT /api/v1/asset-groups/{id}/assets — Update linked assets (add/remove)
"""
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
import requests
import json as json_lib
from app.db.session import SANITATION_SESSION

router = APIRouter(prefix="/asset-groups", tags=["Asset Group Assets"])

FRAPPE_SITE = "https://pberpdev.duckdns.org"


def _get_frappe_sid():
    login_url = f"{FRAPPE_SITE}/api/method/login"
    resp = requests.post(login_url, json={"usr": "Administrator", "pwd": "admin123"}, timeout=15)
    data = resp.json()
    if "message" in data and data["message"] == "Logged In":
        for cookie in resp.cookies:
            if cookie.name == "sid":
                return cookie.value
    raise HTTPException(status_code=500, detail="Failed to get Frappe session cookie")


@router.get("/{group_id}/assets")
def get_group_assets(group_id: str):
    """
    Get assets linked to an asset group.
    Reads erp_asset_ids from our DB, then fetches full asset details from ERPNext.
    """
    san_db = SANITATION_SESSION()
    try:
        row = san_db.execute(
            text("SELECT id, group_name, erp_asset_ids FROM asset_group WHERE id = :id"),
            {"id": group_id}
        ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Asset group not found")

        group_id_db, group_name, erp_asset_ids = row

        # Parse JSON array of asset names
        asset_names = []
        if erp_asset_ids:
            try:
                asset_names = json_lib.loads(erp_asset_ids) if isinstance(erp_asset_ids, str) else erp_asset_ids
            except Exception:
                asset_names = []

        # Fetch each asset from ERPNext
        assets = []
        sid = _get_frappe_sid()
        headers = {"Cookie": f"sid={sid}"}

        for asset_name in asset_names:
            try:
                resp = requests.get(
                    f"{FRAPPE_SITE}/api/resource/Asset/{asset_name}",
                    headers=headers,
                    timeout=15,
                )
                if resp.status_code == 200:
                    assets.append(resp.json()["data"])
            except Exception:
                continue  # skip assets that couldn't be fetched

        return {
            "group_id": group_id_db,
            "group_name": group_name,
            "asset_count": len(assets),
            "assets": assets,
        }

    finally:
        san_db.close()


@router.put("/{group_id}/assets")
def update_group_assets(group_id: str, payload: dict):
    """
    Update linked assets for an asset group.
    Payload: { "action": "add" | "remove", "asset_names": ["ASSET-001", "ASSET-002"] }
    """
    action = payload.get("action")
    asset_names = payload.get("asset_names", [])

    if action not in ("add", "remove"):
        raise HTTPException(status_code=400, detail="action must be 'add' or 'remove'")

    if not isinstance(asset_names, list) or not asset_names:
        raise HTTPException(status_code=400, detail="asset_names must be a non-empty list")

    san_db = SANITATION_SESSION()
    try:
        row = san_db.execute(
            text("SELECT id, erp_asset_ids FROM asset_group WHERE id = :id"),
            {"id": group_id}
        ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Asset group not found")

        current_ids = []
        if row[1]:
            try:
                current_ids = json_lib.loads(row[1]) if isinstance(row[1], str) else row[1]
            except Exception:
                current_ids = []

        if action == "add":
            for name in asset_names:
                if name not in current_ids:
                    current_ids.append(name)
        elif action == "remove":
            current_ids = [a for a in current_ids if a not in asset_names]

        san_db.execute(
            text("UPDATE asset_group SET erp_asset_ids = :ids WHERE id = :id"),
            {"ids": json_lib.dumps(current_ids), "id": group_id}
        )
        san_db.commit()

        return {
            "success": True,
            "action": action,
            "asset_count": len(current_ids),
            "erp_asset_ids": current_ids,
        }

    finally:
        san_db.close()