from fastapi import APIRouter, Depends, HTTPException, Query
from typing import Optional
from datetime import date
from sqlalchemy.orm import Session

from app.db.session import get_sanitation_db
from app.schemas.sanitation import (
    SanitationOrderCreate,
    SanitationOrderUpdate,
    SanitationOrderComplete,
    SanitationOrderListResponse,
    SanitationOrderResponse,
    PendingOrdersResponse,
)
from app.services.sanitation_service import (
    create_sanitation_order,
    get_sanitation_orders,
    get_sanitation_order,
    update_sanitation_order,
    complete_sanitation_order,
    delete_sanitation_order,
    get_pending_orders,
)

router = APIRouter(prefix="/sanitation-orders", tags=["Sanitation Orders"])


@router.get("", response_model=SanitationOrderListResponse)
async def list_sanitation_orders(
    status: Optional[str] = Query(None, description="Filter by status"),
    asset_group_id: Optional[str] = Query(None, description="Filter by asset group ID"),
    from_date: Optional[date] = Query(None, description="Start date filter"),
    to_date: Optional[date] = Query(None, description="End date filter"),
    db: Session = Depends(get_sanitation_db),
):
    """List all sanitation orders with optional filters."""
    try:
        orders = get_sanitation_orders(
            db,
            status=status,
            asset_group_id=asset_group_id,
            from_date=from_date,
            to_date=to_date,
        )
        return orders
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch sanitation orders: {str(e)}")


@router.post("", status_code=201)
async def create_sanitation_order_endpoint(
    data: SanitationOrderCreate,
    db: Session = Depends(get_sanitation_db),
):
    """Create a new sanitation order manually."""
    try:
        order = create_sanitation_order(db, data)
        return order
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to create sanitation order: {str(e)}")


@router.get("/pending", response_model=PendingOrdersResponse)
async def get_pending_orders_endpoint(
    asset_group_id: str = Query(..., description="Asset group ID"),
    db: Session = Depends(get_sanitation_db),
):
    """Check pending sanitation orders for an asset group (used for production blocking)."""
    try:
        return get_pending_orders(db, asset_group_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch pending orders: {str(e)}")


@router.get("/{order_id}")
async def get_sanitation_order_endpoint(
    order_id: str,
    db: Session = Depends(get_sanitation_db),
):
    """Get a single sanitation order by ID."""
    order = get_sanitation_order(db, order_id)
    if not order:
        raise HTTPException(status_code=404, detail=f"Sanitation order not found: {order_id}")
    return order


@router.put("/{order_id}")
async def update_sanitation_order_endpoint(
    order_id: str,
    data: SanitationOrderUpdate,
    db: Session = Depends(get_sanitation_db),
):
    """Update a sanitation order (checklist, status, times, notes)."""
    order = update_sanitation_order(db, order_id, data)
    if not order:
        raise HTTPException(status_code=404, detail=f"Sanitation order not found: {order_id}")
    return order


@router.post("/{order_id}/complete")
async def complete_sanitation_order_endpoint(
    order_id: str,
    data: SanitationOrderComplete,
    db: Session = Depends(get_sanitation_db),
):
    """Mark a sanitation order as complete."""
    order = complete_sanitation_order(db, order_id, data)
    if not order:
        raise HTTPException(status_code=404, detail=f"Sanitation order not found: {order_id}")
    return order


@router.delete("/{order_id}", status_code=204)
async def delete_sanitation_order_endpoint(
    order_id: str,
    db: Session = Depends(get_sanitation_db),
):
    """Delete a sanitation order."""
    try:
        delete_sanitation_order(db, order_id)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete sanitation order: {str(e)}")
