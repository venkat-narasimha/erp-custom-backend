from fastapi import APIRouter
from sqlalchemy import text, func
from datetime import datetime, timedelta
from app.db.session import get_sanitation_db

router = APIRouter(prefix="/stats", tags=["Stats"])

@router.get("")
async def get_stats():
    db = next(get_sanitation_db())
    try:
        now = datetime.now()
        week_ago = now - timedelta(days=7)
        fourteen_days_ago = now - timedelta(days=14)

        total = db.execute(text("SELECT COUNT(*) FROM sanitation_order")).scalar()
        pending = db.execute(text("SELECT COUNT(*) FROM sanitation_order WHERE status='Pending'")).scalar()
        in_progress = db.execute(text("SELECT COUNT(*) FROM sanitation_order WHERE status='In Progress'")).scalar()
        completed_this_week = db.execute(text(
            "SELECT COUNT(*) FROM sanitation_order WHERE status='Completed' AND CONCAT(end_date, ' ', COALESCE(end_time, '00:00')) >= :week"
        ), {"week": week_ago.strftime("%Y-%m-%d %H:%M")}).scalar()

        type_rows = db.execute(text(
            "SELECT sanitation_type, COUNT(*) as count FROM sanitation_order GROUP BY sanitation_type ORDER BY count DESC"
        )).fetchall()
        type_breakdown = [{"type": r[0], "count": r[1]} for r in type_rows]

        # All orders by date (last 14 days)
        all_daily_q = """SELECT DATE(CONCAT(start_date, ' ', COALESCE(start_time, '00:00'))) as day, COUNT(*) as count
                         FROM sanitation_order
                         WHERE CONCAT(start_date, ' ', COALESCE(start_time, '00:00')) >= :fourteen_days
                         GROUP BY DATE(CONCAT(start_date, ' ', COALESCE(start_time, '00:00')))
                         ORDER BY day"""
        all_daily_rows = db.execute(text(all_daily_q), {"fourteen_days": fourteen_days_ago.strftime("%Y-%m-%d %H:%M")}).fetchall()
        all_orders_by_date = [{"date": str(r[0]), "count": r[1]} for r in all_daily_rows]

        # Completed orders by date (last 14 days)
        comp_daily_q = """SELECT DATE(CONCAT(end_date, ' ', COALESCE(end_time, '00:00'))) as day, COUNT(*) as count
                          FROM sanitation_order
                          WHERE status='Completed' AND CONCAT(end_date, ' ', COALESCE(end_time, '00:00')) >= :fourteen_days
                          GROUP BY DATE(CONCAT(end_date, ' ', COALESCE(end_time, '00:00')))
                          ORDER BY day"""
        comp_daily_rows = db.execute(text(comp_daily_q), {"fourteen_days": fourteen_days_ago.strftime("%Y-%m-%d %H:%M")}).fetchall()
        completed_by_date = [{"date": str(r[0]), "count": r[1]} for r in comp_daily_rows]

        group_q = "SELECT ag.group_name, COUNT(so.id) as count FROM sanitation_order so JOIN asset_group ag ON so.asset_group_id = ag.id GROUP BY ag.group_name ORDER BY count DESC"
        group_rows = db.execute(text(group_q)).fetchall()
        orders_by_group = [{"group_name": r[0], "count": r[1]} for r in group_rows]

        avg_q = ("SELECT ag.group_name, AVG(TIMESTAMPDIFF(MINUTE, CONCAT(so.start_date, ' ', COALESCE(so.start_time, '00:00')), CONCAT(so.end_date, ' ', COALESCE(so.end_time, '00:00')))) as avg_min "
                 "FROM sanitation_order so JOIN asset_group ag ON so.asset_group_id = ag.id "
                 "WHERE so.status='Completed' AND so.start_date IS NOT NULL AND so.end_date IS NOT NULL "
                 "GROUP BY ag.group_name ORDER BY avg_min DESC")
        avg_rows = db.execute(text(avg_q)).fetchall()
        avg_time_by_group = [{"group_name": r[0], "avg_minutes": round(r[1] or 0, 1)} for r in avg_rows]

        return {
            "success": True,
            "data": {
                "total": total or 0,
                "pending": pending or 0,
                "in_progress": in_progress or 0,
                "completed_this_week": completed_this_week or 0,
                "type_breakdown": type_breakdown,
                "daily_volume": all_orders_by_date,
                "completed_by_date": completed_by_date,
                "orders_by_group": orders_by_group,
                "avg_time_by_group": avg_time_by_group,
            }
        }
    finally:
        db.close()
