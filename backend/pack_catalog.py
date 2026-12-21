"""Bundled pack definitions without platform or storage dependencies."""
from .pack_high_school_math import PACK as HIGH_SCHOOL_MATH
from .pack_high_school_physics import PACK as HIGH_SCHOOL_PHYSICS
from .pack_postgraduate_408 import PACK as POSTGRADUATE_408, PACK_ID as POSTGRADUATE_408_ID
from .pack_postgraduate_math import PACK as POSTGRADUATE_MATH, PACK_ID as POSTGRADUATE_MATH_ID

PACKS = {
    "high_school_physics": HIGH_SCHOOL_PHYSICS,
    "high_school_math": HIGH_SCHOOL_MATH,
    POSTGRADUATE_MATH_ID: POSTGRADUATE_MATH,
    POSTGRADUATE_408_ID: POSTGRADUATE_408,
}
TOOLS = {
    tool_id: (pack_id, tool)
    for pack_id, pack in PACKS.items()
    for tool_id, tool in pack["tools"].items()
}
