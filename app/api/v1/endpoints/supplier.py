from fastapi import APIRouter, Depends, Query, HTTPException
from typing import Optional
from app.schemas.supplier import (
    QuotationListResponse,
    SupplierListResponse,
    QuotationItemListResponse,
)
from app.services.erpnext_service import ERPNextService, get_erpnext_service

router = APIRouter(prefix="/supplier", tags=["Supplier"])


@router.get("/quotations", response_model=QuotationListResponse)
async def get_quotations(
    supplier: Optional[str] = Query(None, description="Filter by supplier name"),
    limit: int = Query(100, ge=1, le=500, description="Max records to return"),
    service: ERPNextService = Depends(get_erpnext_service),
):
    """Get supplier quotations from ERPNext (read-only)."""
    try:
        quotations = service.get_supplier_quotations(supplier=supplier, limit=limit)
        return QuotationListResponse(success=True, count=len(quotations), data=quotations)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch quotations: {str(e)}")


@router.get("/suppliers", response_model=SupplierListResponse)
async def get_suppliers(
    limit: int = Query(100, ge=1, le=500, description="Max records to return"),
    service: ERPNextService = Depends(get_erpnext_service),
):
    """Get all suppliers from ERPNext (read-only)."""
    try:
        suppliers = service.get_suppliers(limit=limit)
        return SupplierListResponse(success=True, count=len(suppliers), data=suppliers)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch suppliers: {str(e)}")


@router.get("/quotations/{quotation_name}/items", response_model=QuotationItemListResponse)
async def get_quotation_items(
    quotation_name: str,
    service: ERPNextService = Depends(get_erpnext_service),
):
    """Get items for a specific quotation."""
    try:
        items = service.get_quotation_items(quotation_name)
        return QuotationItemListResponse(success=True, count=len(items), data=items)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to fetch items: {str(e)}")
