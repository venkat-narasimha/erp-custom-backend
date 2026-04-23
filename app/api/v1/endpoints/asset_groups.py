from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
from sqlalchemy import text
from app.db.session import get_sanitation_db
import uuid

router = APIRouter(prefix="/asset-groups", tags=["Asset Groups"])

class AssetGroupCreate(BaseModel):
    group_name: str
    assets: Optional[str] = None
    location: Optional[str] = None
    notes: Optional[str] = None

@router.get("")
async def list_asset_groups():
    db = next(get_sanitation_db())
    try:
        rows = db.execute(text(
            "SELECT id, group_name, assets, is_active, location, notes, created_at FROM asset_group ORDER BY group_name"
        )).fetchall()
        return {"success": True, "data": [
            {"id": r[0], "group_name": r[1], "assets": r[2], "is_active": bool(r[3]),
             "location": r[4], "notes": r[5], "created_at": str(r[6])}
            for r in rows
        ]} if rows else {"success": True, "data": []}
    finally:
        db.close()

@router.get("/{ag_id}")
async def get_asset_group(ag_id: str):
    db = next(get_sanitation_db())
    try:
        # Group info
        row = db.execute(text(
            "SELECT id, group_name, assets, is_active, location, notes, created_at FROM asset_group WHERE id=:id"
        ), {"id": ag_id}).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Not found")

        group = {
            "id": row[0], "group_name": row[1], "assets": row[2],
            "is_active": bool(row[3]), "location": row[4], "notes": row[5],
            "created_at": str(row[6])
        }

        # Stats — use start_date/end_date columns (not started_at/completed_at)
        stats = db.execute(text("""
            SELECT
                COUNT(*) as total,
                SUM(CASE WHEN status='Pending' THEN 1 ELSE 0 END) as pending,
                SUM(CASE WHEN status='In Progress' THEN 1 ELSE 0 END) as in_progress,
                SUM(CASE WHEN status='Completed' THEN 1 ELSE 0 END) as completed
            FROM sanitation_order WHERE asset_group_id=:id
        """), {"id": ag_id}).fetchone()

        # Avg completion time — only completed orders with both start+end
        avg_row = db.execute(text("""
            SELECT AVG(TIMESTAMPDIFF(MINUTE, CONCAT(start_date, ' ', COALESCE(start_time, '00:00')), CONCAT(end_date, ' ', COALESCE(end_time, '00:00'))))
            FROM sanitation_order
            WHERE asset_group_id=:id AND status='Completed'
            AND start_date IS NOT NULL AND end_date IS NOT NULL
        """), {"id": ag_id}).fetchone()

        # History — all orders for this group
        history_rows = db.execute(text("""
            SELECT id, so_number, production_order, sanitation_type, status,
                   allergen_triggered, created_at,
                   start_date, start_time,
                   end_date, end_time,
                   completed_by, cleaning_notes
            FROM sanitation_order
            WHERE asset_group_id=:id
            ORDER BY created_at DESC
            LIMIT 50
        """), {"id": ag_id}).fetchall()

        # Allergen breakdown
        allergen_rows = db.execute(text("""
            SELECT allergen_triggered, COUNT(*) as cnt
            FROM sanitation_order
            WHERE asset_group_id=:id AND allergen_triggered IS NOT NULL AND allergen_triggered != ''
            GROUP BY allergen_triggered
            ORDER BY cnt DESC
        """), {"id": ag_id}).fetchall()

        return {"success": True, "data": {
            "group": group,
            "stats": {
                "total": stats[0] or 0,
                "pending": stats[1] or 0,
                "in_progress": stats[2] or 0,
                "completed": stats[3] or 0,
                "avg_completion_min": round(avg_row[0], 1) if avg_row[0] else None,
            },
            "history": [
                {
                    "id": r[0], "so_number": r[1], "production_order": r[2],
                    "sanitation_type": r[3], "status": r[4], "allergen_triggered": r[5],
                    "created_at": str(r[6]),
                    "started_at": f"{r[7]} {r[8]}" if r[7] else None,
                    "completed_at": f"{r[9]} {r[10]}" if r[9] else None,
                    "completed_by": r[11], "cleaning_notes": r[12]
                }
                for r in history_rows
            ],
            "allergen_breakdown": [
                {"allergen": r[0], "count": r[1]}
                for r in allergen_rows
            ]
        }}
    finally:
        db.close()

@router.post("")
async def create_asset_group(payload: AssetGroupCreate):
    db = next(get_sanitation_db())
    try:
        gid = str(uuid.uuid4())
        db.execute(text(
            "INSERT INTO asset_group (id, group_name, assets, location, notes, is_active) VALUES (:id, :gn, :assets, :loc, :notes, 1)"
        ), {"id": gid, "gn": payload.group_name, "assets": payload.assets, "loc": payload.location, "notes": payload.notes})
        db.commit()
        return {"success": True, "id": gid}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@router.put("/{ag_id}")
async def update_asset_group(ag_id: str, payload: AssetGroupCreate):
    db = next(get_sanitation_db())
    try:
        db.execute(text(
            "UPDATE asset_group SET group_name=:gn, assets=:assets, location=:loc, notes=:notes WHERE id=:id"
        ), {"gn": payload.group_name, "assets": payload.assets, "loc": payload.location, "notes": payload.notes, "id": ag_id})
        db.commit()
        return {"success": True}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@router.delete("/{ag_id}")
async def delete_asset_group(ag_id: str):
    db = next(get_sanitation_db())
    try:
        db.execute(text("UPDATE asset_group SET is_active=0 WHERE id=:id"), {"id": ag_id})
        db.commit()
        return {"success": True}
    finally:
        db.close()