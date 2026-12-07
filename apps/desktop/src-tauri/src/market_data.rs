//! Version 1 records for historical spot market data.

use serde::{Deserialize, Deserializer, Serialize, de};
use serde_json::Value;
use std::{error::Error, fmt};

pub const MARKET_DATA_VERSION: u64 = 1;
const MAX_SAFE_INTEGER: f64 = 9_007_199_254_740_991.0;

#[derive(Debug, Clone, Copy, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum MarketType {
    Spot,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Instrument {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    pub instrument_id: String,
    pub venue: String,
    pub market_type: MarketType,
    pub base_asset: String,
    pub quote_asset: String,
    pub price_tick: String,
    pub quantity_step: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Deserialize, Serialize)]
#[serde(rename_all = "camelCase", deny_unknown_fields)]
pub struct Candle {
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub version: u64,
    pub instrument_id: String,
    pub venue: String,
    pub provider: String,
    pub source_snapshot_id: String,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub timeframe_ms: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub open_time_ms: u64,
    #[serde(deserialize_with = "deserialize_safe_integer")]
    pub close_time_ms: u64,
    #[serde(deserialize_with = "deserialize_availability")]
    pub available_time_ms: Option<u64>,
    pub complete: bool,
    pub open: String,
    pub high: String,
    pub low: String,
    pub close: String,
    pub volume: String,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum MarketRecord {
    Instrument(Instrument),
    Candle(Candle),
}

#[derive(Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
enum WireRecord {
    Instrument(Instrument),
    Candle(Candle),
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum MarketDataError {
    Shape,
    Version,
    Identifier,
    Assets,
    Amount,
    Timing,
    Availability,
    PriceBounds,
    InstrumentMismatch,
}

impl fmt::Display for MarketDataError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter.write_str(match self {
            Self::Shape => "invalid market-data record fields",
            Self::Version => "unsupported market-data version",
            Self::Identifier => "invalid market-data identifier",
            Self::Assets => "spot instrument must have distinct base and quote assets",
            Self::Amount => "invalid market-data decimal amount",
            Self::Timing => "candle close must be one positive timeframe after open",
            Self::Availability => "invalid candle completeness or availability",
            Self::PriceBounds => "candle open and close must be within its price bounds",
            Self::InstrumentMismatch => "candle instrument identity does not match its metadata",
        })
    }
}

impl Error for MarketDataError {}

fn deserialize_safe_integer<'de, D: Deserializer<'de>>(deserializer: D) -> Result<u64, D::Error> {
    let number = f64::deserialize(deserializer)?;
    if (0.0..=MAX_SAFE_INTEGER).contains(&number) && number.fract() == 0.0 {
        return Ok(number as u64);
    }
    Err(de::Error::custom("expected a nonnegative safe integer"))
}

#[derive(Deserialize)]
struct SafeMilliseconds(#[serde(deserialize_with = "deserialize_safe_integer")] u64);

fn deserialize_availability<'de, D: Deserializer<'de>>(
    deserializer: D,
) -> Result<Option<u64>, D::Error> {
    Ok(Option::<SafeMilliseconds>::deserialize(deserializer)?.map(|time| time.0))
}

fn validate_identifiers(values: &[&str]) -> Result<(), MarketDataError> {
    for value in values {
        let bytes = value.as_bytes();
        if !(1..=128).contains(&bytes.len())
            || !bytes[0].is_ascii_alphanumeric()
            || !bytes[1..]
                .iter()
                .all(|byte| byte.is_ascii_alphanumeric() || b"._:-".contains(byte))
        {
            return Err(MarketDataError::Identifier);
        }
    }
    Ok(())
}

fn validate_amount(value: &str, allow_zero: bool) -> Result<(), MarketDataError> {
    let (whole, fraction) = value
        .split_once('.')
        .map_or((value, None), |(whole, fraction)| (whole, Some(fraction)));
    if value.len() > 64
        || whole.is_empty()
        || (whole.len() > 1 && whole.starts_with('0'))
        || !whole.bytes().all(|byte| byte.is_ascii_digit())
        || fraction.is_some_and(|digits| {
            digits.is_empty()
                || digits.ends_with('0')
                || !digits.bytes().all(|byte| byte.is_ascii_digit())
        })
        || (!allow_zero && value == "0")
    {
        return Err(MarketDataError::Amount);
    }
    Ok(())
}

fn decimal_key(value: &str) -> (usize, &str, &str) {
    let (whole, fraction) = value.split_once('.').unwrap_or((value, ""));
    // Canonical fractions have no trailing zeroes, so prefix order matches numeric order.
    (whole.len(), whole, fraction)
}

impl Instrument {
    fn validate(&self) -> Result<(), MarketDataError> {
        if self.version != MARKET_DATA_VERSION {
            return Err(MarketDataError::Version);
        }
        validate_identifiers(&[
            &self.instrument_id,
            &self.venue,
            &self.base_asset,
            &self.quote_asset,
        ])?;
        if self.base_asset == self.quote_asset {
            return Err(MarketDataError::Assets);
        }
        validate_amount(&self.price_tick, false)?;
        validate_amount(&self.quantity_step, false)
    }
}

impl Candle {
    fn validate(&self) -> Result<(), MarketDataError> {
        if self.version != MARKET_DATA_VERSION {
            return Err(MarketDataError::Version);
        }
        validate_identifiers(&[
            &self.instrument_id,
            &self.venue,
            &self.provider,
            &self.source_snapshot_id,
        ])?;
        if self.timeframe_ms == 0
            || self.close_time_ms.checked_sub(self.open_time_ms) != Some(self.timeframe_ms)
        {
            return Err(MarketDataError::Timing);
        }
        match (self.complete, self.available_time_ms) {
            (true, Some(time)) if time >= self.close_time_ms => {}
            (false, None) => {}
            _ => return Err(MarketDataError::Availability),
        }
        for price in [&self.open, &self.high, &self.low, &self.close] {
            validate_amount(price, false)?;
        }
        validate_amount(&self.volume, true)?;
        let bounds = decimal_key(&self.low)..=decimal_key(&self.high);
        if !bounds.contains(&decimal_key(&self.open)) || !bounds.contains(&decimal_key(&self.close))
        {
            return Err(MarketDataError::PriceBounds);
        }
        Ok(())
    }

    /// Check the instrument identity of a parsed candle.
    pub fn validate_for(&self, instrument: &Instrument) -> Result<(), MarketDataError> {
        if self.instrument_id != instrument.instrument_id || self.venue != instrument.venue {
            return Err(MarketDataError::InstrumentMismatch);
        }
        Ok(())
    }
}

/// Validate a decoded market record and return its canonical JSON representation.
pub fn parse_market_record(value: Value) -> Result<MarketRecord, MarketDataError> {
    match serde_json::from_value(value).map_err(|_| MarketDataError::Shape)? {
        WireRecord::Instrument(instrument) => {
            instrument.validate()?;
            Ok(MarketRecord::Instrument(instrument))
        }
        WireRecord::Candle(candle) => {
            candle.validate()?;
            Ok(MarketRecord::Candle(candle))
        }
    }
}
