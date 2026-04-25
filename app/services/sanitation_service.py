"""
Sanitation Service — CRUD operations for Asset Group and Sanitation Order.

Uses SANITATION_SESSION (erp-custom-db) for CUD operations.
Uses ERPNEXT_SESSION (erp-dev-db-1) for READ-ONLY PO/BOM lookups.
"""
import uuid
import logging
from typing import List, Optional
from datetime import date, time, datetime
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.schemas.sanitation import (
    AssetGroupCreate,
    AssetGroupUpdate,
    AssetGroupResponse,
    AssetGroupBrief,
    SanitationOrderCreate,
    SanitationOrderUpdate,
    SanitationOrderComplete,
    SanitationOrderResponse,
    SanitationOrderListResponse,
    PendingOrdersResponse,
    PendingOrderBrief,
    SanitationType,
    SanitationStatus,
    TriggerRequest,
    TriggerResponse,
    TriggerSkippedResponse,
    TriggerErrorResponse,
)
from app.services.transition_engine import determine_sanitation_type

logger = logging.getLogger(__name__)

# SO number sequence: INSERT into sanitation_sequence, get lastrowid


# ─── Asset Group CRUD ─────────────────────────────────────────────────────────

def create_asset_group(db: Session, data: AssetGroupCreate) -> AssetGroupResponse:
    """Create a new asset group."""
    group_id = str(uuid.uuid4())
    assets_json = __import__('json').dumps(data.assets)

    db.execute(
        text("""
            INSERT INTO asset_group (id, group_name, group_type, assets, is_active, notes, location)
            VALUES (:id, :group_name, :group_type, :assets, :is_active, :notes, :location)
        """),
        {
            "id": group_id,
            "group_name": data.group_name,
            "group_type": data.group_type,
            "assets": assets_json,
            "is_active": data.is_active,
            "notes": data.notes,
            "location": data.location,
        }
    )
    db.commit()

    row = db.execute(
        text("SELECT * FROM asset_group WHERE id = :id"),
        {"id": group_id}
    ).fetchone()

    return _row_to_asset_group(row)


def get_asset_groups(db: Session, is_active: Optional[bool] = None) -> List[AssetGroupResponse]:
    """List all asset groups, optionally filtered by is_active."""
    query = "SELECT * FROM asset_group"
    params = {}
    if is_active is not None:
        query += " WHERE is_active = :is_active"
        params["is_active"] = is_active
    query += " ORDER BY created_at DESC"

    rows = db.execute(text(query), params).fetchall()
    return [_row_to_asset_group(row) for row in rows]


def get_asset_group(db: Session, group_id: str) -> Optional[AssetGroupResponse]:
    """Get a single asset group by ID."""
    row = db.execute(
        text("SELECT * FROM asset_group WHERE id = :id"),
        {"id": group_id}
    ).fetchone()
    return _row_to_asset_group(row) if row else None


def update_asset_group(db: Session, group_id: str, data: AssetGroupUpdate) -> Optional[AssetGroupResponse]:
    """Update an asset group."""
    updates = {}
    if data.group_name is not None:
        updates["group_name"] = data.group_name
    if data.group_type is not None:
        updates["group_type"] = data.group_type
    if data.assets is not None:
        updates["assets"] = __import__('json').dumps(data.assets)
    if data.is_active is not None:
        updates["is_active"] = data.is_active
    if data.notes is not None:
        updates["notes"] = data.notes
    if data.location is not None:
        updates["location"] = data.location

    if not updates:
        return get_asset_group(db, group_id)

    set_clause = ", ".join(f"{k} = :{k}" for k in updates.keys())
    updates["id"] = group_id

    db.execute(
        text(f"UPDATE asset_group SET {set_clause} WHERE id = :id"),
        updates
    )
    db.commit()
    return get_asset_group(db, group_id)


def delete_asset_group(db: Session, group_id: str) -> bool:
    """Delete an asset group. Fails if sanitation orders exist."""
    # Check for existing sanitation orders
    count = db.execute(
        text("SELECT COUNT(*) FROM sanitation_order WHERE asset_group_id = :id"),
        {"id": group_id}
    ).fetchone()[0]

    if count > 0:
        raise ValueError(f"Cannot delete asset group with {count} existing sanitation orders")

    db.execute(text("DELETE FROM asset_group WHERE id = :id"), {"id": group_id})
    db.commit()
    return True


def _row_to_asset_group(row) -> AssetGroupResponse:
    """Convert a SQL row to AssetGroupResponse."""
    import json
    assets = row.assets
    if isinstance(assets, str):
        assets = json.loads(assets)
    return AssetGroupResponse(
        id=row.id,
        group_name=row.group_name,
        group_type=row.group_type,
        assets=assets,
        is_active=row.is_active,
        notes=row.notes,
        last_production_order=row.last_production_order,
        last_production_date=row.last_production_date,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


# ─── Sanitation Order CRUD ────────────────────────────────────────────────────

def generate_so_number(db: Session) -> str:
    """Generate next SO-XXXXX number from sequence table."""
    db.execute(text("INSERT INTO sanitation_sequence VALUES (NULL)"))
    db.commit()
    seq_id = db.execute(text("SELECT LAST_INSERT_ID()")).fetchone()[0]
    return f"SO-{seq_id:05d}"


def create_sanitation_order(db: Session, data: SanitationOrderCreate) -> SanitationOrderResponse:
    """Create a new sanitation order (manual creation)."""
    order_id = str(uuid.uuid4())
    so_number = generate_so_number(db)

    checklist = data.cleaning_checklist
    if checklist:
        checklist_json = __import__('json').dumps(checklist.model_dump())
    else:
        checklist_json = None

    db.execute(
        text("""
            INSERT INTO sanitation_order
            (id, so_number, production_order, asset_group_id, allergen_triggered,
             sanitation_type, status, cleaning_checklist)
            VALUES
            (:id, :so_number, :production_order, :asset_group_id, :allergen_triggered,
             :sanitation_type, :status, :cleaning_checklist)
        """),
        {
            "id": order_id,
            "so_number": so_number,
            "production_order": data.production_order,
            "asset_group_id": data.asset_group_id,
            "allergen_triggered": data.allergen_triggered,
            "sanitation_type": data.sanitation_type.value,
            "status": SanitationStatus.PENDING.value,
            "cleaning_checklist": checklist_json,
        }
    )
    db.commit()

    row = db.execute(
        text("SELECT so.*, ag.group_name FROM sanitation_order so LEFT JOIN asset_group ag ON so.asset_group_id = ag.id WHERE so.id = :id"),
        {"id": order_id}
    ).fetchone()

    return _row_to_sanitation_order(row)


def get_sanitation_orders(
    db: Session,
    status: Optional[str] = None,
    asset_group_id: Optional[str] = None,
    from_date: Optional[date] = None,
    to_date: Optional[date] = None,
) -> SanitationOrderListResponse:
    """List sanitation orders with optional filters."""
    query = "SELECT so.*, ag.group_name FROM sanitation_order so LEFT JOIN asset_group ag ON so.asset_group_id = ag.id WHERE 1=1"
    params = {}

    if status:
        query += " AND status = :status"
        params["status"] = status
    if asset_group_id:
        query += " AND asset_group_id = :asset_group_id"
        params["asset_group_id"] = asset_group_id
    if from_date:
        query += " AND start_date >= :from_date"
        params["from_date"] = from_date
    if to_date:
        query += " AND start_date <= :to_date"
        params["to_date"] = to_date

    query += " ORDER BY created_at DESC"

    rows = db.execute(text(query), params).fetchall()
    data = [_row_to_sanitation_order(row) for row in rows]
    return SanitationOrderListResponse(success=True, count=len(data), data=data)


def get_sanitation_order(db: Session, order_id: str) -> Optional[SanitationOrderResponse]:
    """Get a single sanitation order by ID."""
    row = db.execute(
        text("SELECT so.*, ag.group_name FROM sanitation_order so LEFT JOIN asset_group ag ON so.asset_group_id = ag.id WHERE so.id = :id"),
        {"id": order_id}
    ).fetchone()
    return _row_to_sanitation_order(row) if row else None


def update_sanitation_order(
    db: Session, order_id: str, data: SanitationOrderUpdate
) -> Optional[SanitationOrderResponse]:
    """Update a sanitation order."""
    updates = {}
    if data.start_date is not None:
        updates["start_date"] = data.start_date
    if data.start_time is not None:
        updates["start_time"] = data.start_time
    if data.end_date is not None:
        updates["end_date"] = data.end_date
    if data.end_time is not None:
        updates["end_time"] = data.end_time
    if data.status is not None:
        updates["status"] = data.status.value
    if data.cleaning_checklist is not None:
        updates["cleaning_checklist"] = __import__('json').dumps(data.cleaning_checklist.model_dump())
    if data.cleaning_notes is not None:
        updates["cleaning_notes"] = data.cleaning_notes

    if not updates:
        return get_sanitation_order(db, order_id)

    set_clause = ", ".join(f"{k} = :{k}" for k in updates.keys())
    updates["id"] = order_id

    db.execute(
        text(f"UPDATE sanitation_order SET {set_clause} WHERE id = :id"),
        updates
    )
    db.commit()
    return get_sanitation_order(db, order_id)


def complete_sanitation_order(
    db: Session, order_id: str, data: SanitationOrderComplete
) -> Optional[SanitationOrderResponse]:
    """Mark a sanitation order as complete."""
    now = datetime.utcnow()
    db.execute(
        text("""
            UPDATE sanitation_order
            SET status = :status,
                end_date = :end_date,
                end_time = :end_time,
                completed_by = :completed_by,
                cleaning_notes = :cleaning_notes
            WHERE id = :id
        """),
        {
            "id": order_id,
            "status": SanitationStatus.COMPLETED.value,
            "end_date": now.date(),
            "end_time": now.time(),
            "completed_by": data.completed_by,
            "cleaning_notes": data.cleaning_notes,
        }
    )
    db.commit()

    # Update asset_group.last_production_order
    order = get_sanitation_order(db, order_id)
    if order:
        db.execute(
            text("""
                UPDATE asset_group
                SET last_production_order = :po,
                    last_production_date = :date
                WHERE id = :id
            """),
            {
                "id": order.asset_group_id,
                "po": order.production_order,
                "date": now,
            }
        )
        db.commit()

    return get_sanitation_order(db, order_id)


def delete_sanitation_order(db: Session, order_id: str) -> bool:
    """Delete a sanitation order."""
    db.execute(text("DELETE FROM sanitation_order WHERE id = :id"), {"id": order_id})
    db.commit()
    return True


def get_pending_orders(db: Session, asset_group_id: str) -> PendingOrdersResponse:
    """Get pending sanitation orders for an asset group (for production blocking)."""
    rows = db.execute(
        text("""
            SELECT so.id, so.so_number, so.production_order, so.sanitation_type,
                   so.status, ag.group_name
            FROM sanitation_order so
            JOIN asset_group ag ON so.asset_group_id = ag.id
            WHERE so.asset_group_id = :asset_group_id
              AND so.status IN ('Pending', 'In Progress')
            ORDER BY so.created_at DESC
        """),
        {"asset_group_id": asset_group_id}
    ).fetchall()

    orders = [
        PendingOrderBrief(
            id=row[0],
            so_number=row[1],
            production_order=row[2],
            sanitation_type=SanitationType(row[3]),
            status=SanitationStatus(row[4]),
            asset_group_name=row[5],
        )
        for row in rows
    ]

    return PendingOrdersResponse(
        pending=len(orders) > 0,
        count=len(orders),
        orders=orders,
    )


def _delta_to_time(val):
    """MariaDB TIME columns return timedelta in SQLAlchemy — convert to time."""
    if val is None:
        return None
    if isinstance(val, datetime):  # already a datetime/time object
        return val.time() if hasattr(val, 'time') else val
    if hasattr(val, 'total_seconds'):  # timedelta
        return (datetime.min + val).time()
    return val


def _row_to_sanitation_order(row) -> SanitationOrderResponse:
    """Convert a SQL row to SanitationOrderResponse."""
    import json
    checklist = row.cleaning_checklist
    if checklist and isinstance(checklist, str):
        checklist = json.loads(checklist)
    return SanitationOrderResponse(
        id=row.id,
        so_number=row.so_number,
        production_order=row.production_order,
        asset_group_id=row.asset_group_id,
        allergen_triggered=row.allergen_triggered,
        sanitation_type=SanitationType(row.sanitation_type),
        start_date=row.start_date,
        start_time=_delta_to_time(row.start_time),
        end_date=row.end_date,
        end_time=_delta_to_time(row.end_time),
        status=SanitationStatus(row.status),
        cleaning_checklist=checklist,
        cleaning_notes=row.cleaning_notes,
        completed_by=row.completed_by,
        created_at=row.created_at,
        updated_at=row.updated_at,
        group_name=getattr(row, "group_name", None),
    )


# ─── Trigger ─────────────────────────────────────────────────────────────────

def trigger_sanitation(
    erp_db: Session,
    san_db: Session,
    request: TriggerRequest,
) -> TriggerResponse | TriggerSkippedResponse | TriggerErrorResponse:
    """
    Called by Frappe server script when a Work Order is completed.

    1. Resolve bom_no and asset_group_id from Work Order if not provided
    2. Check if BOM is allergen (READ from ERPNext DB)
    3. Determine sanitation_type via transition engine
    4. Create Sanitation Order in custom DB
    5. Update asset_group.last_production_order

    Returns TriggerResponse, TriggerSkippedResponse, or TriggerErrorResponse.
    """
    # ── Resolve bom_no and asset_group_id from Work Order if not provided ──
    wo_row = erp_db.execute(
        text("""
            SELECT bom_no, custom_asset_group, production_item
            FROM `tabWork Order`
            WHERE name = :wo_name AND docstatus = 1
            LIMIT 1
        """),
        {"wo_name": request.production_order}
    ).fetchone()

    if not wo_row:
        return TriggerErrorResponse(
            error=f"Work Order not found or not submitted: {request.production_order}",
            asset_group_id=request.asset_group_id,
        )

    bom_no = request.bom_no or wo_row[0]   # WO's default BOM
    asset_group_id = request.asset_group_id or wo_row[1]  # UUID stored in custom_asset_group

    # ── Check if BOM is an allergen BOM + get allergen items (JSON field) ──
    bom_row = erp_db.execute(
        text("""
            SELECT custom_is_allergen, custom_bom_allergen_items
            FROM `tabBOM`
            WHERE name = :bom_no AND docstatus = 1
            LIMIT 1
        """),
        {"bom_no": bom_no}
    ).fetchone()

    if not bom_row:
        return TriggerErrorResponse(
            error=f"BOM not found or not submitted: {bom_no}",
            asset_group_id=asset_group_id,
        )

    bom_is_allergen = bool(bom_row[0])

    if not bom_is_allergen:
        logger.info(f"Non-allergen BOM {bom_no} — skipping sanitation")
        return TriggerSkippedResponse(skipped=True, reason="Non-allergen BOM")

    # Get allergen items from BOM custom_bom_allergen_items (JSON text field)
    # Field stores JSON array of allergen names, e.g. '["Peanut", "Dairy"]'
    bom_allergen_json = bom_row[1] if len(bom_row) > 1 else None
    allergen_items = []
    if bom_allergen_json:
        try:
            import json as _json
            allergen_items = _json.loads(bom_allergen_json) if bom_allergen_json else []
        except Exception:
            logger.warning(f"Failed to parse BOM allergen JSON for {bom_no}: {bom_allergen_json}")
            allergen_items = []

    # Get current sequence from Work Order (optional field)
    seq_row = erp_db.execute(
        text("""
            SELECT custom_production_sequence
            FROM `tabWork Order`
            WHERE name = :wo_name AND docstatus = 1
            LIMIT 1
        """),
        {"wo_name": request.production_order}
    ).fetchone()

    current_sequence = seq_row[0] if seq_row else None

    # Determine sanitation type using transition engine
    san_type, allergen_triggered, checklist = determine_sanitation_type(
        erp_db=erp_db,
        san_db=san_db,
        asset_group_id=asset_group_id,
        current_po=request.production_order,
        bom_no=bom_no,
        bom_is_allergen=bom_is_allergen,
        allergen_items=allergen_items,
        current_sequence=current_sequence,
    )

    # Create sanitation order
    order_id = str(uuid.uuid4())
    so_number = generate_so_number(san_db)

    checklist_json = __import__('json').dumps(checklist.model_dump())

    san_db.execute(
        text("""
            INSERT INTO sanitation_order
            (id, so_number, production_order, asset_group_id, allergen_triggered,
             sanitation_type, status, cleaning_checklist)
            VALUES
            (:id, :so_number, :production_order, :asset_group_id, :allergen_triggered,
             :sanitation_type, :status, :cleaning_checklist)
        """),
        {
            "id": order_id,
            "so_number": so_number,
            "production_order": request.production_order,
            "asset_group_id": asset_group_id,
            "allergen_triggered": allergen_triggered,
            "sanitation_type": san_type.value,
            "status": SanitationStatus.PENDING.value,
            "cleaning_checklist": checklist_json,
        }
    )
    san_db.commit()

    logger.info(
        f"Created Sanitation Order {so_number}: type={san_type.value}, "
        f"allergen={allergen_triggered}, production_order={request.production_order}"
    )

    return TriggerResponse(
        id=order_id,
        so_number=so_number,
        sanitation_type=san_type,
        status=SanitationStatus.PENDING,
    )
