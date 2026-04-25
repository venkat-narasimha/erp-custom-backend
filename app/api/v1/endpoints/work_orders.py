from fastapi import APIRouter, Query
from sqlalchemy import text
from app.db.session import ERPNEXT_SESSION

router = APIRouter(prefix="/work-orders", tags=["Work Orders"])

@router.get("")
async def list_work_orders(status: str = Query(None), workstation: str = Query(None)):
    erp_db = ERPNEXT_SESSION()
    try:
        query = 'SELECT name, qty, status, production_item, bom_no, docstatus FROM `tabWork Order` WHERE docstatus=1'
        params = {}
        if status:
            query += ' AND status=:status'
            params['status'] = status
        if workstation:
            query += ' AND custom_workstation=:ws'
            params['ws'] = workstation
        query += ' ORDER BY modified DESC LIMIT 50'
        rows = erp_db.execute(text(query), params).fetchall()
        data = []
        for r in rows:
            data.append({"name": r[0], "qty": r[1] or 0, "status": r[2], "production_item": r[3], "bom_no": r[4], "docstatus": r[5]})
        return {'success': True, 'data': data}
    finally:
        erp_db.close()

@router.get('/{wo_name}')
async def get_work_order(wo_name: str):
    erp_db = ERPNEXT_SESSION()
    try:
        row = erp_db.execute(text('SELECT * FROM `tabWork Order` WHERE name=:name'), {'name': wo_name}).fetchone()
        if not row:
            return {'success': False, 'error': 'Work order not found'}
        cols = list(row.keys())
        return {'success': True, 'data': dict(zip(cols, row))}
    finally:
        erp_db.close()