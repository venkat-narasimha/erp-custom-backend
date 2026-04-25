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

    Returns 207 with partial success if some IDs are invalid.
    Returns full updated asset list on success.
    """
    erp_asset_ids = payload.get("erp_asset_ids", [])
    if not isinstance(erp_asset_ids, list) or not erp_asset_ids:
        raise HTTPException(status_code=400, detail="erp_asset_ids must be a non-empty list")

    san_db = SANITATION_SESSION()
    try:
        # Verify group exists
        group = san_db.execute(
            text("SELECT id, group_name FROM asset_group WHERE id = :id"),
            {"id": group_id}
        ).fetchone()
        if not group:
            raise HTTPException(status_code=404, detail="Asset group not found")

        # Validate IDs exist — use IN clause, MariaDB doesn't support = ANY with list params
        placeholders = ', '.join([f':id_{i}' for i in range(len(erp_asset_ids))])
        param_dict = {f'id_{i}': eid for i, eid in enumerate(erp_asset_ids)}
        valid_rows = san_db.execute(
            text(f"SELECT id FROM erp_assets WHERE id IN ({placeholders})"),
            param_dict
        ).fetchall()
        valid_ids = set(row[0] for row in valid_rows)
        invalid_ids = [id for id in erp_asset_ids if id not in valid_ids]

        # Insert only if not already linked (idempotent)
        linked = []
        skipped = []
        for erp_id in erp_asset_ids:
            if erp_id not in valid_ids:
                continue  # skip invalid IDs silently (already caught above)
            # Check if already linked
            existing = san_db.execute(text("""
                SELECT id FROM asset_group_asset
                WHERE asset_group_id = :ag_id AND erp_asset_id = :erp_id
            """), {"ag_id": group_id, "erp_id": erp_id}).fetchone()
            if existing:
                skipped.append(erp_id)
                continue
            san_db.execute(text("""
                INSERT INTO asset_group_asset (id, asset_group_id, erp_asset_id)
                VALUES (:id, :ag_id, :erp_id)
            """), {"id": str(uuid.uuid4()), "ag_id": group_id, "erp_id": erp_id})
            linked.append(erp_id)

        san_db.commit()

        # Fetch updated linked assets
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

        result = {
            "success": True,
            "group_id": group_id,
            "group_name": group[1],
            "asset_count": len(assets),
            "assets": assets,
            "linked_count": len(linked),
            "skipped_count": len(skipped),
        }

        if invalid_ids:
            result["success"] = False
            result["invalid_ids"] = invalid_ids
            return result

        return result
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
