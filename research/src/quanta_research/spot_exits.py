"""Close-confirmed protective exits for an existing historical spot position."""

from dataclasses import dataclass
from fractions import Fraction

from quanta_research.strategy_runtime import MarketIntent


@dataclass(frozen=True, slots=True)
class ExitPolicy:
    stop_bps: int | None = None
    target_bps: int | None = None

    def __post_init__(self):
        for threshold in (self.stop_bps, self.target_bps):
            if threshold is not None and (type(threshold) is not int or not 0 < threshold < 10000):
                raise ValueError("Exit thresholds must be 1–9999 basis points.")

    def evaluate(self, account, trigger):
        if not account.quantity or (self.stop_bps is None and self.target_bps is None):
            return None
        # Late OHLC must not retroactively apply to a subsequently changed position.
        if not account.fills or account.fills[-1].at_ms > trigger.candle["openTimeMs"]:
            return None
        entry = account.basis / account.quantity
        if self.stop_bps is not None and Fraction(trigger.candle["low"]) <= entry*(10000-self.stop_bps)/10000:
            return "stop_loss", MarketIntent("sell")
        if self.target_bps is not None and Fraction(trigger.candle["high"]) >= entry*(10000+self.target_bps)/10000:
            return "take_profit", MarketIntent("sell")
        return None
