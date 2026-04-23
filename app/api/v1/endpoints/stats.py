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

        total = db.execute(text("SELECT COUNT(*) FROM sanitation_order")).scalar()
        pending = db.execute(text("SELECT COUNT(*) FROM sanitation_order WHERE status='Pending'")).scalar()
        in_progress = db.execute(text("SELECT COUNT(*) FROM sanitation_order WHERE status='In Progress'")).scalar()
        completed_this_week = db.execute(text(
            "SELECT COUNT(*) FROM sanitation_order WHERE status='Completed' AND completed_at >= :week"
        ), {"week": week_ago.isoformat()}).scalar()

        # Type breakdown
        type_rows = db.execute(text(
            "SELECT sanitation_type, COUNT(*) as count FROM sanitation_order GROUP BY sanitation_type ORDER BY count DESC"
        )).fetchall()
        type_breakdown = [{"type": r[0], "count": r[1]} for r in type_rows]

        # Daily volume (last 14 days)
        daily_rows = db.execute(text(
            "SELECT DATE(completed_at) as day, COUNT(*) as count "
            "FROM sanitation_order WHERE status='Completed' AND completed_at >= :fourteen_days "
            "GROUP BY DATE(completed_at) ORDER BY day"
        ), {"fourteen_days": (now - timedelta(days=14)).isoformat()}).fetchall()
        daily_volume = [{"date": str(r[0]), "count": r[1]} for r in daily_rows]

        # Orders by asset group
        group_rows = db.execute(text(
            "SELECT ag.name, COUNT(so.id) as count "
            "FROM sanitation_order so "
            "JOIN asset_group ag ON so.asset_group_id = ag.id "
            "GROUP BY ag.name ORDER BY count DESC"
        )).fetchall()
        orders_by_group = [{"group_name": r[0], "count": r[1]} for r in group_rows]

        # Avg completion time by asset group (in minutes)
        avg_rows = db.execute(text(
            "SELECT ag.name, AVG(TIMESTAMPDIFF(MINUTE, so.started_at, so.completed_at)) as avg_min "
            "FROM sanitation_order so "
            "JOIN asset_group ag ON so.asset_group_id = ag.id "
            "WHERE so.status='Completed' AND so.completed_at IS NOT NULL AND so.started_at IS NOT NULL "
            "GROUP BY ag.name ORDER BY avg_min DESC"
        )).fetchall()
        avg_time_by_group = [{"group_name": r[0], "avg_minutes": round(r[1] or 0, 1)} for r in avg_rows]

        return {
            "success": True,
            "data": {
                "total": total or 0,
                "pending": pending or 0,
                "in_progress": in_progress or 0,
                "completed_this_week": completed_this_week or 0,
                "type_breakdown": type_breakdown,
                "daily_volume": daily_volume,
                "orders_by_group": orders_by_group,
                "avg_time_by_group": avg_time_by_group,
            }
        }
    finally:
        db.close()