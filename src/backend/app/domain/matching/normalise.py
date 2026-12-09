"""Value normalisation for the matching engine: GPA scales and language test equivalence.

Pure functions. Both conversions are approximations and the engine says so in its explanation:
- GPA: a linear conversion to the 4.0 scale the requirements use (`gpa / scale * 4`), rounded
  half up to two decimals. Real institutions convert some scales differently, so a result that
  rests on a conversion always names it.
- IELTS and TOEFL iBT: the commonly published concordance between IELTS bands and TOEFL iBT
  score ranges (IELTS_BANDS). It is a guide, not an institution's rule, and it is not checked
  against an official table yet; a band or score outside it gives no answer (None).
"""

from decimal import ROUND_HALF_UP, Decimal
from typing import Optional, Tuple

GPA_RULE_SCALE = 4

# (IELTS band, lowest TOEFL iBT score, highest TOEFL iBT score), best band first.
IELTS_BANDS: Tuple[Tuple[float, int, int], ...] = (
    (9.0, 118, 120),
    (8.5, 115, 117),
    (8.0, 110, 114),
    (7.5, 102, 109),
    (7.0, 94, 101),
    (6.5, 79, 93),
    (6.0, 60, 78),
    (5.5, 46, 59),
    (5.0, 35, 45),
)


class NormaliseError(ValueError):
    """The value cannot be normalised; the message says why and is safe to show."""


def convert_gpa(gpa: float, scale: float, target: float = GPA_RULE_SCALE) -> float:
    """`gpa` on a 0..`scale` scale as a 0..`target` GPA, rounded half up to two decimals."""
    if scale is None or scale <= 0:
        raise NormaliseError("The GPA scale in your profile is not valid.")
    if gpa < 0 or gpa > scale:
        raise NormaliseError(
            "Your GPA %s is outside the 0 to %s scale in your profile." % (gpa, scale)
        )
    if scale == target:
        return float(gpa)
    converted = Decimal(str(gpa)) * Decimal(str(target)) / Decimal(str(scale))
    return float(converted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def toefl_range_of_ielts(band: float) -> Optional[Tuple[int, int]]:
    """The TOEFL iBT range that matches an IELTS band, or None if the band is not in the table."""
    for ielts, low, high in IELTS_BANDS:
        if ielts == band:
            return low, high
    return None


def ielts_band_of_toefl(score: float) -> Optional[float]:
    """The IELTS band whose TOEFL range contains `score`, or None below the table."""
    for ielts, low, high in IELTS_BANDS:
        if low <= score <= high:
            return ielts
    return None
