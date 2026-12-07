/** Version 1 records for historical spot market data. */
export const MARKET_DATA_VERSION = 1;

type RecordIdentity = {
  version: typeof MARKET_DATA_VERSION;
  instrumentId: string;
  venue: string;
};

export type Instrument = RecordIdentity & {
  kind: "instrument";
  marketType: "spot";
  baseAsset: string;
  quoteAsset: string;
  priceTick: string;
  quantityStep: string;
};

export type Candle = RecordIdentity & {
  kind: "candle";
  provider: string;
  sourceSnapshotId: string;
  timeframeMs: number;
  openTimeMs: number;
  closeTimeMs: number;
  open: string;
  high: string;
  low: string;
  close: string;
  volume: string;
} & ({ complete: true; availableTimeMs: number } | { complete: false; availableTimeMs: null });

export type MarketRecord = Instrument | Candle;
type JsonObject = Record<string, unknown>;

const identifierPattern = /^[A-Za-z0-9][A-Za-z0-9._:-]*(?![\s\S])/;
const amountPattern = /^(?:0|[1-9][0-9]*)(?:\.[0-9]*[1-9])?(?![\s\S])/;
const sharedFields = ["version", "kind", "instrumentId", "venue"];
const instrumentFields = [...sharedFields, "marketType", "baseAsset", "quoteAsset", "priceTick", "quantityStep"];
const candleFields = [
  ...sharedFields, "provider", "sourceSnapshotId", "timeframeMs", "openTimeMs", "closeTimeMs",
  "availableTimeMs", "complete", "open", "high", "low", "close", "volume",
];

function requireFields(value: JsonObject, fields: string[]): void {
  if (Object.keys(value).length !== fields.length || !fields.every((field) => Object.hasOwn(value, field))) {
    throw new TypeError("Unexpected or missing market-data fields.");
  }
}

function identifier(value: unknown): string {
  if (typeof value !== "string" || value.length > 128 || !identifierPattern.test(value)) {
    throw new TypeError("Invalid market-data identifier.");
  }
  return value;
}

function amount(value: unknown): string {
  if (typeof value !== "string" || value.length > 64 || !amountPattern.test(value)) {
    throw new TypeError("Invalid market-data decimal amount.");
  }
  return value;
}

function positiveAmount(value: unknown): string {
  const decimal = amount(value);
  if (decimal === "0") throw new TypeError("Expected a positive market-data decimal amount.");
  return decimal;
}

function milliseconds(value: unknown): number {
  if (typeof value !== "number" || !Number.isSafeInteger(value) || value < 0) {
    throw new TypeError("Invalid market-data milliseconds.");
  }
  return value + 0;
}

function decimalLessThan(left: string, right: string): boolean {
  const [leftWhole, leftFraction = ""] = left.split(".");
  const [rightWhole, rightFraction = ""] = right.split(".");
  if (leftWhole.length !== rightWhole.length) return leftWhole.length < rightWhole.length;
  if (leftWhole !== rightWhole) return leftWhole < rightWhole;
  // Canonical fractions have no trailing zeroes, so prefix order matches numeric order.
  return leftFraction < rightFraction;
}

function parseInstrument(value: JsonObject, identity: RecordIdentity): Instrument {
  requireFields(value, instrumentFields);
  const baseAsset = identifier(value.baseAsset);
  const quoteAsset = identifier(value.quoteAsset);
  if (value.marketType !== "spot" || baseAsset === quoteAsset) {
    throw new TypeError("Expected a spot instrument with distinct base and quote assets.");
  }
  return {
    ...identity, kind: "instrument", marketType: "spot", baseAsset, quoteAsset,
    priceTick: positiveAmount(value.priceTick),
    quantityStep: positiveAmount(value.quantityStep),
  };
}

function parseCandle(value: JsonObject, identity: RecordIdentity): Candle {
  requireFields(value, candleFields);
  const timeframeMs = milliseconds(value.timeframeMs);
  const openTimeMs = milliseconds(value.openTimeMs);
  const closeTimeMs = milliseconds(value.closeTimeMs);
  if (timeframeMs === 0 || closeTimeMs - openTimeMs !== timeframeMs) {
    throw new TypeError("Candle close must be one positive timeframe after open.");
  }

  const open = positiveAmount(value.open);
  const high = positiveAmount(value.high);
  const low = positiveAmount(value.low);
  const close = positiveAmount(value.close);
  if ([open, close].some((price) => decimalLessThan(price, low) || decimalLessThan(high, price))) {
    throw new TypeError("Candle open and close must be within its price bounds.");
  }

  const candle = {
    ...identity, kind: "candle" as const,
    provider: identifier(value.provider),
    sourceSnapshotId: identifier(value.sourceSnapshotId),
    timeframeMs, openTimeMs, closeTimeMs, open, high, low, close, volume: amount(value.volume),
  };
  if (value.complete === true) {
    const availableTimeMs = milliseconds(value.availableTimeMs);
    if (availableTimeMs < closeTimeMs) throw new TypeError("Candle is available before its close.");
    return { ...candle, complete: true, availableTimeMs };
  }
  if (value.complete === false && value.availableTimeMs === null) {
    return { ...candle, complete: false, availableTimeMs: null };
  }
  throw new TypeError("Invalid candle completeness or availability.");
}

/** Validate a decoded market record and return its canonical JSON representation. */
export function parseMarketRecord(value: unknown): MarketRecord {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    throw new TypeError("Expected a market-data record.");
  }
  const record = value as JsonObject;
  if (record.version !== MARKET_DATA_VERSION) throw new TypeError("Unsupported market-data version.");
  const identity = {
    version: MARKET_DATA_VERSION,
    instrumentId: identifier(record.instrumentId),
    venue: identifier(record.venue),
  } as const;
  switch (record.kind) {
    case "instrument": return parseInstrument(record, identity);
    case "candle": return parseCandle(record, identity);
    default: throw new TypeError("Unknown market-data record kind.");
  }
}

/** Check the instrument identity of a parsed candle. */
export function validateCandleForInstrument(candle: Candle, instrument: Instrument): void {
  if (candle.instrumentId !== instrument.instrumentId || candle.venue !== instrument.venue) {
    throw new TypeError("Candle instrument identity does not match its metadata.");
  }
}
