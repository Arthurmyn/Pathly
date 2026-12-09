"""Matching engine (DIP-37): pure Python, independent of the web layer and the database."""

from app.domain.matching.engine import Match, evaluate
from app.domain.matching.normalise import convert_gpa, ielts_band_of_toefl, toefl_range_of_ielts
from app.domain.matching.operators import Operator, OperatorError, apply

__all__ = [
    "Match",
    "Operator",
    "OperatorError",
    "apply",
    "convert_gpa",
    "evaluate",
    "ielts_band_of_toefl",
    "toefl_range_of_ielts",
]
