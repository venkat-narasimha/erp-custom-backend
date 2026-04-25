"""
GET /api/v1/sanitation/wo-list — List all Work Orders from ERPNext with allergen and blocking info.
"""
from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from app.db.session import ERPNEXT_SESSION
import json

router = APIRouter(prefix="/sanitation", tags=["WO List"])


@router.get("/wo-list")
def wo_list():
    """
    List all Work Orders from ERPNext (docstatus=1 only, submitted).
    Returns WO name, status, production item, BOM allergen info, asset group, and blocking status.
    """
    erp_db = ERPNEXT_SESSION()

    try:
        rows = erp_db.execute(
            text("""
                SELECT
                    wo.name,
                    wo.qty,
                    wo.status,
                    wo.production_item,
                    wo.bom_no,
                    wo.custom_asset_group,
                    wo.custom_production_sequence,
                    wo.docstatus,
                    wo.actual_end_date,
                    bom.custom_is_allergen as bom_allergen_flag,
                    bom.custom_bom_allergen_items
                FROM `tabWork Order` wo
                LEFT JOIN `tabBOM` bom ON bom.name = wo.bom_no
                WHERE wo.docstatus = 1
                ORDER BY wo.modified DESC
                LIMIT 100
            """)
        ).fetchall()

        from app.db.session import SANITATION_SESSION
        san_db = SANITATION_SESSION()

        result = []
        for row in rows:
            name, qty, status, production_item, bom_no, asset_group, sequence, docstatus, end_date, bom_allergen_flag, bom_allergen_items = row
            bom_allergen = bom_allergen_flag  # alias

            # Parse allergen items
            allergen_items = []
            if bom_allergen_items:
                try:
                    allergen_items = json.loads(bom_allergen_items) if bom_allergen_items else []
                except Exception:
                    allergen_items = []

            # Detect if BOM is missing (LEFT JOIN returns NULL when BOM doesn't exist)
            bom_missing = bom_allergen is None and bom_allergen_items is None
            is_allergen = bool(bom_allergen) if not bom_missing else False

            # Check blocking status
            blocking = None
            if asset_group:
                blocked_row = san_db.execute(
                    text("""
                        SELECT id, so_number, sanitation_type, status
                        FROM sanitation_order
                        WHERE asset_group_id = :ag_id
                          AND status != 'Completed'
                        ORDER BY created_at DESC
                        LIMIT 1
                    """),
                    {"ag_id": asset_group}
                ).fetchone()

                if blocked_row:
                    blocking = {
                        "id": blocked_row[0],
                        "so_number": blocked_row[1],
                        "sanitation_type": blocked_row[2],
                        "status": blocked_row[3],
                    }

                # Get asset group name
                ag_row = san_db.execute(
                    text("SELECT group_name FROM asset_group WHERE id = :id LIMIT 1"),
                    {"id": asset_group}
                ).fetchone()
                asset_group_name = ag_row[0] if ag_row else asset_group
            else:
                asset_group_name = None

            result.append({
                "work_order": name,
                "qty": qty or 0,
                "status": status,
                "docstatus": docstatus,
                "production_item": production_item,
                "bom_no": bom_no,
                "asset_group_id": asset_group,
                "asset_group_name": asset_group_name,
                "production_sequence": sequence,
                "actual_end_date": str(end_date) if end_date else None,
                "is_allergen_bom": is_allergen,
                "allergen_items": allergen_items,
                "blocking": blocking,
            })

        san_db.close()
        return {"data": result, "total": len(result)}

    finally:
        erp_db.close()
