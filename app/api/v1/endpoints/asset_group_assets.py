"""
GET /api/v1/asset-groups/{id}/assets — Get linked assets for an asset group
POST /api/v1/asset-groups/{id}/assets — Add assets to group
DELETE /api/v1/asset-groups/{id}/assets/{erp_asset_id} — Remove asset from group
"""
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from app.db.session import SANITATION_SESSION
import uuid

router = APIRouter(prefix="/asset-groups", tags=["Asset Group Assets"])


@router.get("/{group_id}/assets")
def get_group_assets(group_id: str):
    """
    Get assets linked to an asset group via junction table.
    Returns data from erp_assets joined via asset_group_asset.
    """
    san_db = SANITATION_SESSION()
    try:
        # Verify group exists
        group = san_db.execute(
            text("SELECT id, group_name FROM asset_group WHERE id = :id"),
            {"id": group_id}
        ).fetchone()
        if not group:
            raise HTTPException(status_code=404, detail="Asset group not found")

        # Get linked assets via junction table + erp_assets
        rows = san_db.execute(text("""
            SELECT a.id, a.erp_asset_name, a.asset_name, a.asset_category, a.location, a.status
            FROM asset_group_asset aga
            JOIN erp_assets a ON aga.erp_asset_id = a.id
            WHERE aga.asset_group_id = :group_id
            ORDER BY a.asset_name
        """), {"group_id": group_id}).fetchall()

        assets = [
            {
                "erp_asset_id": r[0],
                "erp_asset_name": r[1],
                "asset_name": r[2],
                "asset_category": r[3],
                "location": r[4],
                "status": r[5],
            }
            for r in rows
        ]

        return {
            "group_id": group[0],
            "group_name": group[1],
            "asset_count": len(assets),
            "assets": assets,
        }
    finally:
        san_db.close()


@router.post("/{group_id}/assets")
def add_assets_to_group(group_id: str, payload: dict):
    """
    Add assets to an asset group.
    Payload: { "erp_asset_ids": [1, 2, 3] }
    """
    erp_asset_ids = payload.get("erp_asset_ids", [])
    if not isinstance(erp_asset_ids, list) or not erp_asset_ids:
        raise HTTPException(status_code=400, detail="erp_asset_ids must be a non-empty list")

    san_db = SANITATION_SESSION()
    try:
        # Verify group exists
        group = san_db.execute(
            text("SELECT id FROM asset_group WHERE id = :id"),
            {"id": group_id}
        ).fetchone()
        if not group:
            raise HTTPException(status_code=404, detail="Asset group not found")

        # Insert junction records, skip duplicates
        for erp_id in erp_asset_ids:
            san_db.execute(text("""
                INSERT IGNORE INTO asset_group_asset (id, asset_group_id, erp_asset_id)
                VALUES (:id, :ag_id, :erp_id)
            """), {"id": str(uuid.uuid4()), "ag_id": group_id, "erp_id": erp_id})

        san_db.commit()

        # Return updated count
        count = san_db.execute(text("""
            SELECT COUNT(*) FROM asset_group_asset WHERE asset_group_id = :id
        """), {"id": group_id}).scalar()

        return {"success": True, "asset_count": count}
    finally:
        san_db.close()


@router.delete("/{group_id}/assets/{erp_asset_id}")
def remove_asset_from_group(group_id: str, erp_asset_id: int):
    """Remove a single asset from an asset group."""
    san_db = SANITATION_SESSION()
    try:
        result = san_db.execute(text("""
            DELETE FROM asset_group_asset
            WHERE asset_group_id = :ag_id AND erp_asset_id = :erp_id
        """), {"ag_id": group_id, "erp_id": erp_asset_id})
        san_db.commit()

        if result.rowcount == 0:
            raise HTTPException(status_code=404, detail="Link not found")

        return {"success": True}
    finally:
        san_db.close()
