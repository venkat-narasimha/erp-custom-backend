from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from typing import Optional
from sqlalchemy import text
from app.db.session import get_sanitation_db

router = APIRouter(prefix="/workstations", tags=["Workstations"])

class WorkstationCreate(BaseModel):
    workstation_id: str
    group_name: str
    is_active: bool = True

@router.get("")
async def list_workstations(is_active: Optional[bool] = None):
    db = next(get_sanitation_db())
    try:
        if is_active is not None:
            rows = db.execute(text("SELECT id, workstation_id, group_name, is_active FROM workstations WHERE is_active = :v"), {"v": is_active}).fetchall()
        else:
            rows = db.execute(text("SELECT id, workstation_id, group_name, is_active FROM workstations")).fetchall()
        return {"success": True, "data": [{"id": r[0], "workstation_id": r[1], "group_name": r[2], "is_active": bool(r[3])} for r in rows]} if rows else {"success": True, "data": []}
    finally:
        db.close()

@router.get("/{wid}")
async def get_workstation(wid: str):
    db = next(get_sanitation_db())
    try:
        row = db.execute(text("SELECT id, workstation_id, group_name, is_active FROM workstations WHERE workstation_id = :id"), {"id": wid}).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Not found")
        return {"success": True, "data": {"id": row[0], "workstation_id": row[1], "group_name": row[2], "is_active": bool(row[3])}}
    finally:
        db.close()

@router.post("")
async def create_workstation(payload: WorkstationCreate):
    db = next(get_sanitation_db())
    try:
        result = db.execute(text("INSERT INTO workstations (workstation_id, group_name, is_active) VALUES (:wid, :gn, :ia) RETURNING id"), {"wid": payload.workstation_id, "gn": payload.group_name, "ia": payload.is_active})
        db.commit()
        return {"success": True, "id": result.fetchone()[0]}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@router.put("/{wid}")
async def update_workstation(wid: str, payload: WorkstationCreate):
    db = next(get_sanitation_db())
    try:
        db.execute(text("UPDATE workstations SET group_name=:gn, is_active=:ia WHERE workstation_id=:wid"), {"gn": payload.group_name, "ia": payload.is_active, "wid": wid})
        db.commit()
        return {"success": True}
    except Exception as e:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(e))
    finally:
        db.close()

@router.delete("/{wid}")
async def delete_workstation(wid: str):
    db = next(get_sanitation_db())
    try:
        db.execute(text("UPDATE workstations SET is_active=0 WHERE workstation_id=:wid"), {"wid": wid})
        db.commit()
        return {"success": True}
    finally:
        db.close()