from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.db.session import get_erpnext_db, get_sanitation_db
from app.schemas.sanitation import (
    TriggerRequest,
    TriggerResponse,
    TriggerSkippedResponse,
    TriggerErrorResponse,
)
from app.services.sanitation_service import trigger_sanitation

router = APIRouter(prefix="/sanitation", tags=["Sanitation Trigger"])


@router.post(
    "/trigger",
    status_code=201,
    responses={
        201: {"model": TriggerResponse},
        200: {"model": TriggerSkippedResponse},
        400: {"model": TriggerErrorResponse},
    },
)
async def trigger_sanitation_endpoint(
    request: TriggerRequest,
    erp_db: Session = Depends(get_erpnext_db),
    san_db: Session = Depends(get_sanitation_db),
):
    """
    Called by Frappe server script when a Production Order with allergen BOM is completed.

    Flow:
    1. FastAPI reads ERPNext DB (READ-only) — check BOM allergen fields
    2. FastAPI applies 3-layer transition logic to determine sanitation_type
    3. FastAPI writes Sanitation Order to custom DB (erp-custom-db)
    4. FastAPI updates asset_group.last_production_order

    Returns:
    - 201: Sanitation Order created (TriggerResponse)
    - 200: No sanitation needed — non-allergen BOM (TriggerSkippedResponse)
    - 400: Error (TriggerErrorResponse)
    """
    try:
        result = trigger_sanitation(erp_db, san_db, request)

        if isinstance(result, TriggerSkippedResponse):
            return result
        elif isinstance(result, TriggerErrorResponse):
            raise HTTPException(status_code=400, detail=result.model_dump())
        else:
            return result

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Trigger failed: {str(e)}")
