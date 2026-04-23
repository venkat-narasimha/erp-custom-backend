from pydantic import BaseModel
from typing import Optional, List
from datetime import date


class QuotationBase(BaseModel):
    name: str
    supplier: Optional[str] = None
    quotation_date: Optional[date] = None
    status: Optional[str] = None
    total: Optional[float] = None
    currency: Optional[str] = None
    company: Optional[str] = None

    class Config:
        from_attributes = True


class QuotationListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[QuotationBase]


class SupplierBase(BaseModel):
    name: str
    supplier_name: Optional[str] = None
    supplier_group: Optional[str] = None

    class Config:
        from_attributes = True


class SupplierListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[SupplierBase]


class QuotationItemBase(BaseModel):
    item_code: Optional[str] = None
    item_name: Optional[str] = None
    qty: Optional[float] = None
    rate: Optional[float] = None
    amount: Optional[float] = None
    supplier: Optional[str] = None

    class Config:
        from_attributes = True


class QuotationItemListResponse(BaseModel):
    success: bool = True
    count: int
    data: List[QuotationItemBase]
