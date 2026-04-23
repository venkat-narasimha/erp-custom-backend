from sqlalchemy import text
from typing import List, Optional
from app.db.session import ERPNEXT_SESSION
from app.schemas.supplier import (
    QuotationBase,
    SupplierBase,
    QuotationItemBase,
)


class ERPNextService:
    def __init__(self):
        self.session = ERPNEXT_SESSION()

    def _close(self):
        self.session.close()

    def get_supplier_quotations(
        self, supplier: Optional[str] = None, limit: int = 100
    ) -> List[QuotationBase]:
        if supplier:
            query = text("""
                SELECT name, supplier, transaction_date, status,
                       total, currency, company
                FROM `tabSupplier Quotation`
                WHERE supplier = :supplier
                ORDER BY creation DESC
                LIMIT :limit
            """)
            params = {"supplier": supplier, "limit": limit}
        else:
            query = text("""
                SELECT name, supplier, transaction_date, status,
                       total, currency, company
                FROM `tabSupplier Quotation`
                ORDER BY creation DESC
                LIMIT :limit
            """)
            params = {"limit": limit}

        result = self.session.execute(query, params)
        return [QuotationBase(**dict(row._mapping)) for row in result]

    def get_suppliers(self, limit: int = 100) -> List[SupplierBase]:
        query = text("""
            SELECT name, supplier_name, supplier_group
            FROM  i JOIN  q ON i.parent = q.name`tabSupplier`
            ORDER BY creation DESC
            LIMIT :limit
        """)
        result = self.session.execute(query, {"limit": limit})
        return [SupplierBase(**dict(row._mapping)) for row in result]

    def get_quotation_items(
        self, quotation_name: str
    ) -> List[QuotationItemBase]:
        query = text("""
            SELECT i.item_code, i.item_name, i.qty, i.rate, i.amount, q.supplier
            FROM `tabSupplier Quotation Item` i
            JOIN `tabSupplier Quotation` q ON i.parent = q.name
            WHERE i.parent = :quotation_name
        """)
        result = self.session.execute(query, {"quotation_name": quotation_name})
        return [QuotationItemBase(**dict(row._mapping)) for row in result]


def get_erpnext_service() -> ERPNextService:
    service = ERPNextService()
    try:
        yield service
    finally:
        service._close()
