"""Within-replay robustness objectives derived from chronological equity marks."""

from fractions import Fraction

WINDOW_COUNT = 3


def worst_window_return(result: dict) -> Fraction | None:
    """Return the smallest compounded equity change across three consecutive windows."""
    marks = result["marks"]
    if not result["fills"] or len(marks) < WINDOW_COUNT:
        return None

    opening_equity = Fraction(result["config"]["initial_cash"])
    returns = []
    for window in range(1, WINDOW_COUNT + 1):
        end = len(marks) * window // WINDOW_COUNT - 1
        closing_equity = Fraction(marks[end]["equity"])
        if opening_equity <= 0:
            return None
        returns.append((closing_equity - opening_equity) / opening_equity)
        opening_equity = closing_equity
    return min(returns)
