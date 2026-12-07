"""Versioned documentation for the Strategy Studio component catalogue."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ComponentMetadata:
    """Plain text for inspecting a component before using it in a strategy."""

    title: str
    summary: str
    behavior: str
    example: str
    limitations: str

    @classmethod
    def parse(cls, raw: object) -> "ComponentMetadata":
        """Validate optional author-provided metadata without interpreting markup."""
        bounds = {"title": 80, "summary": 240, "behavior": 600, "example": 400, "limitations": 400}
        if not isinstance(raw, dict) or raw.keys() != bounds.keys():
            raise ValueError("Invalid Python component metadata fields.")
        for field, limit in bounds.items():
            value = raw[field]
            if not isinstance(value, str) or not value.strip() or len(value.encode()) > limit:
                raise ValueError(f"Invalid Python component metadata for {field}.")
        return cls(**raw)


def _comparison(title: str, operator: str, example: str) -> ComponentMetadata:
    return ComponentMetadata(
        title, "Compare two numeric inputs on the current bar.",
        f"Evaluate left {operator} right when both inputs are available.",
        example, "An unavailable input gives an unavailable condition.",
    )


BUILTIN_METADATA = {
    "close": ComponentMetadata(
        "Close price", "Read the price of the most recent completed candle.",
        "Expose its close as an integer at eight-decimal precision.",
        "A close of 12.5 is 1,250,000,000 atoms.",
        "The close becomes available only when the candle is complete and revealed by replay.",
    ),
    "high": ComponentMetadata(
        "Candle high", "Read the highest traded price in the completed candle.",
        "Expose the high as integer atoms when the candle becomes available.",
        "A candle high of 12.5 is 1,250,000,000 atoms.",
        "Requires the full candle in chronological replay or preview.",
    ),
    "low": ComponentMetadata(
        "Candle low", "Read the lowest traded price in the completed candle.",
        "Expose the low as integer atoms when the candle becomes available.",
        "A candle low of 10.25 is 1,025,000,000 atoms.",
        "Requires the full candle in chronological replay or preview.",
    ),
    "difference": ComponentMetadata(
        "Difference", "Subtract one numeric series from another.",
        "Return left minus right using integer values.",
        "A value of 9 minus 2 gives 7.",
        "An unavailable input gives an unavailable result. Compare series in the same units.",
    ),
    "bollinger_upper": ComponentMetadata(
        "Upper Bollinger band", "Track a rolling mean plus two population standard deviations.",
        "Round the mean and the population standard deviation down to integers before summing.",
        "For a two-value window of 3 and 7, the upper band is 9.",
        "Uses a fixed multiplier of two and requires a full contiguous window.",
    ),
    "bollinger_lower": ComponentMetadata(
        "Lower Bollinger band", "Track a rolling mean minus two population standard deviations.",
        "Round the mean and the population standard deviation down to integers before subtracting.",
        "For a two-value window of 3 and 7, the lower band is 1.",
        "Uses a fixed multiplier of two and requires a full contiguous window.",
    ),
    "constant": ComponentMetadata(
        "Constant", "Supply a fixed number to another component.",
        "Emit the configured integer on every bar.",
        "Use 5,000,000,000 atoms to compare a price or scaled indicator against 50.",
        "Use the same units and scale as the component receiving the number.",
    ),
    "sma": ComponentMetadata(
        "Simple moving average", "Average a rolling window of equally weighted inputs.",
        "Sum the last period values, including the current bar, then divide and round down.",
        "With period 3, values 2, 4 and 6 yield 4.",
        "Requires a full contiguous window. An unavailable input resets the window.",
    ),
    "ema": ComponentMetadata(
        "Exponential moving average", "Smooth an input while giving newer values more weight.",
        "Seed with a simple average. Then round down (2 × current + (period − 1) × prior EMA) ÷ (period + 1).",
        "With period 3 and seed 4, an input of 8 moves the EMA to 6.",
        "Requires period known inputs to seed. An unavailable input starts a new seed window.",
    ),
    "rsi": ComponentMetadata(
        "Relative strength index", "Measure the balance of average gains and losses on a scale from 0 to 100.",
        "Use Wilder smoothing on gains and losses. A flat series yields 50, and gains without losses yield 100.",
        "A continuously rising window produces 100 once the initial averages are available.",
        "A period of 14 requires 14 price changes and therefore 15 consecutive inputs. A gap resets the calculation.",
    ),
    "rolling_high": ComponentMetadata(
        "Rolling high", "Find the largest value in a recent window.",
        "Keep the maximum of the last period inputs, including the current bar.",
        "With period 3, values 2, 7 and 4 yield 7.",
        "Requires a contiguous full window. Add a lag to compare against an earlier window.",
    ),
    "rolling_low": ComponentMetadata(
        "Rolling low", "Find the smallest value in a recent window.",
        "Keep the minimum of the last period inputs, including the current bar.",
        "With period 3, values 2, 7 and 4 yield 2.",
        "Requires a contiguous full window. Add a lag to compare against an earlier window.",
    ),
    "lag": ComponentMetadata(
        "Lag", "Read a numeric input from an earlier bar.",
        "Return the input from period bars before the current observation.",
        "A lag of 1 on inputs 2, 7 and 4 yields unavailable, 2 and 7.",
        "Needs period earlier observations. An unavailable input clears the history.",
    ),
    "lt": _comparison("Less than", "<", "3 < 5 yields true. Equal values yield false."),
    "gt": _comparison("Greater than", ">", "5 > 3 yields true. Equal values yield false."),
    "ge": _comparison("Greater than or equal", "≥", "5 ≥ 5 yields true."),
    "le": _comparison("Less than or equal", "≤", "5 ≤ 5 yields true."),
    "cross_above": ComponentMetadata(
        "Cross above", "Detect a move from at or below another series to above it.",
        "Require prior left ≤ right and current left > right.",
        "Left 2 with right 2, followed by left 3 with right 2, yields a cross.",
        "Both inputs must be available on the current and preceding bars.",
    ),
    "cross_below": ComponentMetadata(
        "Cross below", "Detect a move from at or above another series to below it.",
        "Require prior left ≥ right and current left < right.",
        "Left 2 with right 2, followed by left 1 with right 2, yields a cross.",
        "Both inputs must be available on the current and preceding bars.",
    ),
    "and": ComponentMetadata(
        "All conditions", "Require both conditions to be true.",
        "Combine the available inputs with Boolean AND.",
        "True and false yields false.",
        "An unavailable input gives an unavailable condition, even when the other input is false.",
    ),
    "or": ComponentMetadata(
        "Any condition", "Require either condition to be true.",
        "Combine the available inputs with Boolean OR.",
        "True or false yields true.",
        "An unavailable input gives an unavailable condition, even when the other input is true.",
    ),
    "not": ComponentMetadata(
        "Invert condition", "Reverse a condition's Boolean result.",
        "Convert true to false and false to true.",
        "The inverse of false is true.",
        "An unavailable input stays unavailable.",
    ),
}
