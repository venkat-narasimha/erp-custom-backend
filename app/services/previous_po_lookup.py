"""
3-Layer Previous PO Lookup for Asset Sanitation System.

Layer 1: custom_production_sequence on the current Work Order (if populated)
Layer 2: Most recent completed Work Order by actual_end_date timestamp
Layer 3: asset_group.last_production_order (cached, updated on each completion)

Returns: work_order name or None
"""
import logging
from typing import Optional
from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)


def lookup_previous_production_order(
    erp_db: Session,
    san_db: Session,
    asset_group_id: str,
    current_wo: str,
    current_sequence: Optional[int] = None,
) -> Optional[str]:
    """
    Find the previous work order for an asset group using 3-layer fallback.

    Args:
        erp_db: ERPNext DB session (READ-only) — used for Layers 1 & 2
        san_db: Sanitation DB session — used for Layer 3
        asset_group_id: UUID of the asset group
        current_wo: Name of the current work order
        current_sequence: custom_production_sequence from current WO (if available)

    Returns:
        Name of the previous work order, or None if not found
    """
    # Layer 1: Sequence-based lookup
    if current_sequence is not None and current_sequence > 1:
        prev_sequence = current_sequence - 1
        result = erp_db.execute(
            text("""
                SELECT wo.name
                FROM `tabWork Order` wo
                WHERE wo.custom_asset_group = :asset_group_id
                  AND wo.custom_production_sequence = :seq
                  AND wo.docstatus = 1
                  AND wo.status = 'Completed'
                ORDER BY wo.actual_end_date DESC
                LIMIT 1
            """),
            {"asset_group_id": asset_group_id, "seq": prev_sequence}
        ).fetchone()

        if result:
            logger.info(f"Layer 1 hit: prev WO = {result[0]} (sequence {prev_sequence})")
            return result[0]

    # Layer 2: Most recent completed WO by actual_end_date
    result = erp_db.execute(
        text("""
            SELECT wo.name
            FROM `tabWork Order` wo
            WHERE wo.custom_asset_group = :asset_group_id
              AND wo.name != :current_wo
              AND wo.docstatus = 1
              AND wo.status = 'Completed'
              AND wo.actual_end_date IS NOT NULL
            ORDER BY wo.actual_end_date DESC
            LIMIT 1
        """),
        {"asset_group_id": asset_group_id, "current_wo": current_wo}
    ).fetchone()

    if result:
        logger.info(f"Layer 2 hit: prev WO = {result[0]} (by actual_end_date)")
        return result[0]

    # Layer 3: Cached last_production_order from asset_group table
    result = san_db.execute(
        text("""
            SELECT last_production_order
            FROM asset_sanitation.asset_group
            WHERE id = :asset_group_id
              AND last_production_order IS NOT NULL
              AND last_production_order != :current_wo
        """),
        {"asset_group_id": asset_group_id, "current_wo": current_wo}
    ).fetchone()

    if result:
        logger.info(f"Layer 3 hit: prev WO = {result[0]} (cached)")
        return result[0]

    logger.warning(f"All 3 layers missed for asset_group={asset_group_id}, current_wo={current_wo}")
    return None
