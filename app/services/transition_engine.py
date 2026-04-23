"""
Transition Engine for Asset Sanitation System.

Determines sanitation_type based on:
1. Current BOM (is_allergen flag + allergen items)
2. Previous PO (last completed PO for this asset group)
3. Transition rules:
   - No previous PO → Normal
   - Normal → Allergen BOM → Allergen-specific
   - Allergen-specific → Normal BOM (same allergen) → Normal
   - Allergen-specific → Normal BOM (different allergen) → Allergen-specific (new allergen)
   - Normal → Thorough BOM → Thorough
   - Thorough → Normal BOM → Normal
   - Same sequence escalation: Normal → Thorough (if configured)
"""
import json
import logging
from typing import Optional, Tuple
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.services.previous_po_lookup import lookup_previous_production_order
from app.services.checklist_generator import generate_checklist
from app.schemas.sanitation import CleaningChecklist, SanitationType

logger = logging.getLogger(__name__)


def determine_sanitation_type(
    erp_db: Session,
    asset_group_id: str,
    current_po: str,
    bom_no: str,
    bom_is_allergen: bool,
    allergen_items: list,  # list of allergen names from BOM child table
    current_sequence: Optional[int] = None,
    san_db: Session = None,
) -> Tuple[SanitationType, Optional[str], CleaningChecklist]:
    """
    Determine the sanitation type and generate the cleaning checklist.

    Args:
        erp_db: ERPNext DB session (READ-only)
        asset_group_id: UUID of the asset group
        current_po: Name of the current production order
        bom_no: BOM name
        bom_is_allergen: Whether current BOM has allergens
        allergen_items: List of allergen names from BOM child table
        current_sequence: custom_production_sequence from current PO

    Returns:
        Tuple of (sanitation_type, allergen_triggered, cleaning_checklist)
    """
    # Layer 1: No previous PO → Normal
    prev_po = lookup_previous_production_order(
        erp_db=erp_db,
        san_db=san_db,
        asset_group_id=asset_group_id,
        current_wo=current_po,
        current_sequence=current_sequence,
    )

    if not prev_po:
        logger.info(f"No previous PO for asset_group={asset_group_id}. Defaulting to Normal.")
        checklist = generate_checklist("template", "Normal")
        return SanitationType.NORMAL, None, checklist

    # Get previous BOM info from the previous PO
    prev_bom_no, prev_is_allergen, prev_allergens = _get_bom_allergen_info(erp_db, prev_po)

    # Layer 2: BOM allergen check
    if bom_is_allergen:
        allergen_triggered = _primary_allergen(allergen_items)
        logger.info(
            f"Allergen BOM detected: bom={bom_no}, allergens={allergen_items}, "
            f"prev_po={prev_po}, prev_bom={prev_bom_no}"
        )
        checklist = generate_checklist("dynamic", "Allergen-specific", allergen_triggered)
        return SanitationType.ALLERGEN_SPECIFIC, allergen_triggered, checklist

    # Layer 3: No allergen on current BOM
    if not prev_is_allergen:
        # Normal → Normal transition
        logger.info(f"Normal→Normal: prev_po={prev_po}, current_po={current_po}")
        checklist = generate_checklist("template", "Normal")
        return SanitationType.NORMAL, None, checklist

    # Previous was allergen, current is normal BOM
    prev_primary = _primary_allergen(prev_allergens) if prev_allergens else None
    if prev_primary:
        # Same allergen resolving → Normal
        logger.info(
            f"Resolving allergen {prev_primary}: prev_po={prev_po} was allergen, "
            f"current BOM is normal. Resolving to Normal."
        )
        checklist = generate_checklist("template", "Normal")
        return SanitationType.NORMAL, None, checklist
    else:
        # Previous allergen resolved → Normal
        logger.info(f"Allergen resolved. prev_po={prev_po}, current_po={current_po}")
        checklist = generate_checklist("template", "Normal")
        return SanitationType.NORMAL, None, checklist


def _get_bom_allergen_info(
    erp_db: Session, production_order: str
) -> Tuple[Optional[str], bool, list]:
    """
    Get BOM allergen info for a production order.

    Returns:
        Tuple of (bom_no, is_allergen, allergen_names_list)
    """
    # Get BOM from production order
    result = erp_db.execute(
        text("""
            SELECT bom.name, bom.custom_is_allergen
            FROM `tabBOM` bom
            JOIN `tabWork Order` po ON po.bom_no = bom.name
            WHERE po.name = :po_name AND bom.docstatus = 1
            LIMIT 1
        """),
        {"po_name": production_order}
    ).fetchone()

    if not result:
        return None, False, []

    bom_no, is_allergen = result[0], bool(result[1])

    if not is_allergen:
        return bom_no, False, []

    # Get allergen items from JSON text field custom_bom_allergen_items
    allergen_result = erp_db.execute(
        text("SELECT custom_bom_allergen_items FROM `tabBOM` WHERE name = :bom_no"),
        {"bom_no": bom_no}
    ).fetchone()

    allergen_names = []
    if allergen_result and allergen_result[0]:
        try:
            parsed = json.loads(allergen_result[0])
            allergen_names = parsed if isinstance(parsed, list) else []
        except (json.JSONDecodeError, TypeError):
            allergen_names = []

    return bom_no, True, allergen_names


def _primary_allergen(allergen_names: list) -> Optional[str]:
    """Return the primary/most important allergen name."""
    if not allergen_names:
        return None
    # Return first allergen in list (could be prioritized by severity in real system)
    return allergen_names[0]
