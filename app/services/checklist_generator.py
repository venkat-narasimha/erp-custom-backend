"""
Checklist Generator for Asset Sanitation System.

Generates cleaning checklists in three modes:
- template: Predefined list per sanitation type (from hardcoded templates)
- dynamic: Allergen-specific items based on BOM allergen data
- manual: Empty items array — user fills in
"""
from typing import List, Optional
import logging
from app.schemas.sanitation import CleaningChecklist, ChecklistItem

logger = logging.getLogger(__name__)

# Template checklists per sanitation type
TEMPLATES = {
    "Normal": [
        ChecklistItem(item="Wipe all surfaces", cleaned=False, method="Detergent solution"),
        ChecklistItem(item="Flush system with water", cleaned=False, method="Hot water flush"),
        ChecklistItem(item="Clean filters", cleaned=False, method="Brush + rinse"),
        ChecklistItem(item="Sanitize contact surfaces", cleaned=False, method="Food-grade sanitizer"),
    ],
    "Thorough": [
        ChecklistItem(item="Hot water flush (90°C)", cleaned=False, method="Hot water"),
        ChecklistItem(item="Apply detergent solution", cleaned=False, method="Detergent"),
        ChecklistItem(item="Scrub all surfaces", cleaned=False, method="Mechanical scrub"),
        ChecklistItem(item="Rinse thoroughly", cleaned=False, method="Clean water rinse"),
        ChecklistItem(item="Apply sanitizer", cleaned=False, method="Sanitizer solution"),
        ChecklistItem(item="Air dry", cleaned=False, method="Natural air dry"),
        ChecklistItem(item="Inspect for residue", cleaned=False, method="Visual inspection"),
    ],
    "Allergen-specific": [
        ChecklistItem(item="Apply allergen-specific cleaning agent", cleaned=False, method="Specialized cleaner"),
        ChecklistItem(item="Hot water rinse (85°C)", cleaned=False, method="Hot water flush"),
        ChecklistItem(item="Verify no residue", cleaned=False, method="Visual + swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
}

# Allergen-specific item overrides (keyed by allergen name pattern)
ALLERGEN_ITEMS = {
    "peanut": [
        ChecklistItem(item="Allergen-specific cleaning agent", cleaned=False, method="Peanut-specific solution"),
        ChecklistItem(item="Hot water rinse (85°C)", cleaned=False, method="Hot water"),
        ChecklistItem(item="Verify no peanut residue", cleaned=False, method="Swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
    "dairy": [
        ChecklistItem(item="Acid-based sanitizer", cleaned=False, method="Acid sanitizer"),
        ChecklistItem(item="Hot water flush", cleaned=False, method="Hot water"),
        ChecklistItem(item="Verify no dairy residue", cleaned=False, method="Swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
    "gluten": [
        ChecklistItem(item="Enzyme-based cleaner", cleaned=False, method="Protease enzyme cleaner"),
        ChecklistItem(item="Thorough rinse", cleaned=False, method="Extended water flush"),
        ChecklistItem(item="Verify no gluten residue", cleaned=False, method="Swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
    "soy": [
        ChecklistItem(item="Allergen-specific cleaning agent", cleaned=False, method="Soy-specific solution"),
        ChecklistItem(item="Hot water rinse", cleaned=False, method="Hot water"),
        ChecklistItem(item="Verify no soy residue", cleaned=False, method="Swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
    "fish": [
        ChecklistItem(item="Odor-eliminating cleaner", cleaned=False, method="Specialized odor cleaner"),
        ChecklistItem(item="Sanitizing rinse", cleaned=False, method="Sanitizer solution"),
        ChecklistItem(item="Verify no fish residue", cleaned=False, method="Visual + odor check"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
    "shellfish": [
        ChecklistItem(item="Allergen-specific cleaning agent", cleaned=False, method="Shellfish-specific solution"),
        ChecklistItem(item="Hot water rinse", cleaned=False, method="Hot water"),
        ChecklistItem(item="Verify no shellfish residue", cleaned=False, method="Swab test"),
        ChecklistItem(item="Dispose cleaning materials", cleaned=False, method="Sealed disposal"),
    ],
}


def generate_checklist(
    mode: str,
    sanitation_type: str,
    allergen_name: Optional[str] = None,
) -> CleaningChecklist:
    """
    Generate a cleaning checklist based on mode and type.

    Args:
        mode: "template", "dynamic", or "manual"
        sanitation_type: "Normal", "Thorough", or "Allergen-specific"
        allergen_name: Allergen name from BOM (for dynamic mode)

    Returns:
        CleaningChecklist object with items
    """
    if mode == "manual":
        logger.info(f"Generating manual checklist (empty)")
        return CleaningChecklist(mode="manual", items=[], source=None)

    if mode == "dynamic" and allergen_name:
        # Try allergen-specific items
        allergen_key = _match_allergen_key(allergen_name)
        if allergen_key:
            items = ALLERGEN_ITEMS[allergen_key].copy()
            logger.info(f"Generating dynamic checklist for allergen={allergen_name} (key={allergen_key})")
            return CleaningChecklist(mode="dynamic", items=items, source=allergen_name)

    # Fall back to template
    template_items = TEMPLATES.get(sanitation_type, TEMPLATES["Normal"]).copy()
    logger.info(f"Generating template checklist for type={sanitation_type}")
    return CleaningChecklist(mode="template", items=template_items, source=sanitation_type)


def _match_allergen_key(allergen_name: str) -> Optional[str]:
    """Match an allergen name to a known allergen key."""
    name_lower = allergen_name.lower()
    for key in ALLERGEN_ITEMS:
        if key in name_lower:
            return key
    return None
