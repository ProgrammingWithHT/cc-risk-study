"""Derived metrics: Maintainability Index (Radon's formula) and McCabe/SEI risk levels."""
import math

from .config import LOW_MAX, MEDIUM_MAX


def maintainability_index(volume: float, cc: float, sloc: float, comment_pct: float) -> float:
    """Maintainability Index on a 0-100 scale, as computed by Radon (the tool used by De Silva
    et al.): 100 * (171 - 5.2 ln V - 0.23 G - 16.2 ln L + 50 sin(sqrt(2.46 * rad(C)))) / 171,
    clipped to [0, 100]. V = Halstead volume, G = cyclomatic complexity, L = source lines,
    C = percentage of comment lines."""
    if volume <= 0 or sloc <= 0:
        return 100.0
    nn = (171 - 5.2 * math.log(volume) - 0.23 * cc - 16.2 * math.log(sloc)
          + 50 * math.sin(math.sqrt(2.46 * math.radians(comment_pct))))
    return min(max(0.0, nn * 100 / 171), 100.0)


def risk_level(cc: int) -> str:
    """Low (CC <= 10), Medium (11-20) or High (> 20)."""
    if cc <= LOW_MAX:
        return "Low"
    if cc <= MEDIUM_MAX:
        return "Medium"
    return "High"
