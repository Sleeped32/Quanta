//! Native-owned cursor over verified, availability-ordered historical events.

pub mod saved;

use serde::{Deserialize, Serialize};
use std::{
    io::Write,
    path::PathBuf,
    process::{Command, Stdio},
    time::Instant,
};

const MAX_EVENTS: usize = 20_000;
const MAX_EVENTS_PER_TICK: usize = 128;
const RECENT_EVENTS: usize = 16;
const MAX_VISIBLE_CANDLES: usize = 240;
const MAX_ORDER_QUANTITY_BYTES: usize = 25;
const MAX_SETTLEMENT_INPUT: usize = 16 * 1024 * 1024;
const MAX_SETTLEMENT_OUTPUT: usize = 1024 * 1024;
const MAX_SAFE_TIMESTAMP: u64 = 9_007_199_254_740_991;

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReplayCandle {
    pub open_time_ms: u64,
    pub close_time_ms: u64,
    pub open: String,
    pub high: String,
    pub low: String,
    pub close: String,
    pub volume: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(
    tag = "kind",
    rename_all = "lowercase",
    rename_all_fields = "camelCase"
)]
pub enum ReplayEvent {
    Open { at_ms: u64, price: String },
    Close { at_ms: u64, candle: ReplayCandle },
}

impl ReplayEvent {
    fn at_ms(&self) -> u64 {
        match self {
            Self::Open { at_ms, .. } | Self::Close { at_ms, .. } => *at_ms,
        }
    }

    fn ordering_key(&self) -> (u64, bool, u64) {
        match self {
            Self::Open { at_ms, .. } => (*at_ms, true, *at_ms),
            Self::Close { at_ms, candle } => (*at_ms, false, candle.open_time_ms),
        }
    }

    fn valid(&self) -> bool {
        self.at_ms() <= MAX_SAFE_TIMESTAMP
            && match self {
                Self::Open { price, .. } => !price.is_empty(),
                Self::Close { at_ms, candle } => {
                    candle.open_time_ms < candle.close_time_ms && candle.close_time_ms <= *at_ms
                }
            }
    }
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
pub struct ReplayTimeline {
    pub dataset_id: String,
    pub start_ms: u64,
    instrument: String,
    venue: String,
    timeframe_ms: u64,
    instrument_spec: ReplayInstrument,
    initial_cash: String,
    strategy: Option<ReplayStrategy>,
    more: bool,
    events: Vec<ReplayEvent>,
}

impl ReplayTimeline {
    pub fn strategy_id(&self) -> Option<&str> {
        self.strategy.as_ref().map(|strategy| strategy.id.as_str())
    }
}

#[derive(Deserialize, Serialize)]
struct ReplayStrategy {
    id: String,
    name: String,
    definition: Option<serde_json::Value>,
}

#[derive(Serialize)]
struct StrategyIdentity {
    id: String,
    name: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct StrategyDecision {
    position: usize,
    at_ms: u64,
    action: String,
    reason: String,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct ReplayInstrument {
    instrument_id: String,
    venue: String,
    base_asset: String,
    quote_asset: String,
    #[serde(flatten)]
    market_fields: serde_json::Map<String, serde_json::Value>,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(rename_all = "lowercase")]
pub enum OrderSide {
    Buy,
    Sell,
}

#[derive(Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct Submission {
    position: usize,
    at_ms: u64,
    side: OrderSide,
    quantity: String,
}

#[derive(Clone, Copy, Debug, Deserialize, PartialEq, Serialize)]
#[serde(rename_all = "lowercase")]
enum OrderStatus {
    Pending,
    Filled,
    Cancelled,
    Rejected,
}

#[derive(Clone, Deserialize, Serialize)]
struct ReplayOrder {
    id: u32,
    intent: OrderIntent,
    submitted_ms: u64,
    status: OrderStatus,
    resolved_ms: Option<u64>,
    reason: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
struct OrderIntent {
    side: OrderSide,
    quantity: Option<String>,
}

#[derive(Clone, Deserialize, Serialize)]
struct ReplayFill {
    order_id: u32,
    at_ms: u64,
    price: String,
    quantity: String,
    reference: String,
    gross: String,
    fee: String,
    realized: String,
}

#[derive(Clone, Deserialize, Serialize)]
#[serde(rename_all = "camelCase")]
struct ReplayAccount {
    cash: String,
    quantity: String,
    realized: String,
    equity: String,
    cost_basis: String,
    market_value: String,
    unrealized: String,
    base_asset: String,
    quote_asset: String,
    order_count: usize,
    orders: Vec<ReplayOrder>,
    fills: Vec<ReplayFill>,
}

impl ReplayAccount {
    fn initial(timeline: &ReplayTimeline) -> Self {
        Self {
            cash: timeline.initial_cash.clone(),
            quantity: "0".into(),
            realized: "0".into(),
            equity: timeline.initial_cash.clone(),
            cost_basis: "0".into(),
            market_value: "0".into(),
            unrealized: "0".into(),
            base_asset: timeline.instrument_spec.base_asset.clone(),
            quote_asset: timeline.instrument_spec.quote_asset.clone(),
            order_count: 0,
            orders: Vec::new(),
            fills: Vec::new(),
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
struct SettlementRequest<'a> {
    timeframe_ms: u64,
    strategy: Option<&'a ReplayStrategy>,
    instrument: &'a ReplayInstrument,
    events: &'a [ReplayEvent],
    orders: &'a [Submission],
    clock_ms: Option<u64>,
    complete: bool,
    signal_after: Option<usize>,
}

#[derive(Deserialize)]
struct SettlementResponse {
    valid: bool,
    account: Option<ReplayAccount>,
    error: Option<String>,
    decision: Option<StrategyDecision>,
    position: Option<usize>,
}

struct Settlement {
    account: ReplayAccount,
    decision: Option<StrategyDecision>,
    position: usize,
}

#[derive(Clone, Copy, Deserialize, Serialize)]
#[serde(tag = "kind", rename_all = "snake_case")]
pub enum Breakpoint {
    Event { position: usize },
    Open,
    Close,
    Signal,
}

impl Breakpoint {
    fn matches_market(self, position: usize, event: &ReplayEvent) -> bool {
        match self {
            Self::Event { position: target } => position == target,
            Self::Open => matches!(event, ReplayEvent::Open { .. }),
            Self::Close => matches!(event, ReplayEvent::Close { .. }),
            Self::Signal => false,
        }
    }
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ReplaySnapshot {
    generation: u32,
    revision: u32,
    dataset_id: String,
    instrument: String,
    venue: String,
    timeframe_ms: u64,
    more: bool,
    position: usize,
    complete: bool,
    event: Option<ReplayEvent>,
    clock_ms: Option<u64>,
    playing: bool,
    breakpoint_hit: Option<Breakpoint>,
    recent: Vec<ObservedEvent>,
    strategy: Option<StrategyIdentity>,
    decision: Option<StrategyDecision>,
    account: ReplayAccount,
}

#[derive(Serialize)]
struct ObservedEvent {
    position: usize,
    event: ReplayEvent,
}

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct ObservedCandle {
    available_ms: u64,
    candle: ReplayCandle,
}

#[derive(Clone, Copy)]
struct Playback {
    start: Instant,
    start_ms: u64,
    rate: u8,
    breakpoint: Option<Breakpoint>,
}

#[derive(Clone, Copy, Default)]
struct Cursor {
    position: usize,
    clock_ms: Option<u64>,
    playback: Option<Playback>,
    breakpoint_hit: Option<Breakpoint>,
}

impl Cursor {
    fn advance(&mut self, timeline: &ReplayTimeline, now: Instant) {
        let Some(playback) = &self.playback else {
            return;
        };
        let scaled_nanos = now
            .saturating_duration_since(playback.start)
            .as_nanos()
            .saturating_mul(u128::from(timeline.timeframe_ms) * u128::from(playback.rate));
        let target = (u128::from(playback.start_ms) + scaled_nanos / 1_000_000_000)
            .min(u128::from(MAX_SAFE_TIMESTAMP)) as u64;
        let events = &timeline.events;
        let due = events[self.position..].partition_point(|event| event.at_ms() <= target);
        let end = self.position + due.min(MAX_EVENTS_PER_TICK);
        if let Some(rule) = playback.breakpoint
            && let Some(index) =
                (self.position..end).find(|&index| rule.matches_market(index + 1, &events[index]))
        {
            self.stop_at(rule, index + 1, events);
            return;
        }
        self.position = end;
        let limited = due > MAX_EVENTS_PER_TICK;
        let finished = self.position == events.len();
        self.clock_ms = Some(if limited || finished {
            events[self.position - 1].at_ms()
        } else {
            target
        });
        if finished {
            self.playback = None;
        }
    }
    fn stop_at(&mut self, breakpoint: Breakpoint, position: usize, events: &[ReplayEvent]) {
        self.position = position;
        self.clock_ms = Some(events[position - 1].at_ms());
        self.playback = None;
        self.breakpoint_hit = Some(breakpoint);
    }
}

struct Session {
    generation: u32,
    revision: u32,
    cursor: Cursor,
    timeline: ReplayTimeline,
    python: PathBuf,
    source_checkpoint: Option<u32>,
    orders: Vec<Submission>,
    account: ReplayAccount,
    decision: Option<StrategyDecision>,
}

impl Session {
    fn settle(&self, cursor: Cursor, signal_after: Option<usize>) -> Result<Settlement, String> {
        let request = SettlementRequest {
            timeframe_ms: self.timeline.timeframe_ms,
            strategy: self.timeline.strategy.as_ref(),
            instrument: &self.timeline.instrument_spec,
            events: &self.timeline.events[..cursor.position],
            orders: &self.orders,
            clock_ms: cursor.clock_ms,
            complete: cursor.position == self.timeline.events.len(),
            signal_after,
        };
        let body =
            serde_json::to_vec(&request).map_err(|_| "Could not encode replay settlement.")?;
        if body.len() > MAX_SETTLEMENT_INPUT {
            return Err("The replay context exceeded the settlement size limit.".into());
        }
        let mut child = Command::new(&self.python)
            .env_clear()
            .args(["-I", "-B", "-m", "quanta_research.manual_replay"])
            .stdin(Stdio::piped())
            .stdout(Stdio::piped())
            .stderr(Stdio::null())
            .spawn()
            .map_err(|_| "Could not start historical replay settlement.")?;
        let written = child.stdin.take().expect("piped stdin").write_all(&body);
        let output = child
            .wait_with_output()
            .map_err(|_| "Could not read historical replay settlement.")?;
        if written.is_err()
            || !output.status.success()
            || output.stdout.len() > MAX_SETTLEMENT_OUTPUT
        {
            return Err("Historical replay settlement failed.".into());
        }
        let response: SettlementResponse = serde_json::from_slice(&output.stdout)
            .map_err(|_| "Invalid historical replay settlement response.")?;
        if !response.valid {
            return Err(response
                .error
                .unwrap_or_else(|| "Historical replay settlement failed.".into()));
        }
        let position = response
            .position
            .ok_or("Missing settled replay position.")?;
        let matches_signal = signal_at(response.decision.as_ref(), position);
        let valid_position = match signal_after {
            Some(after) => {
                position > after
                    && (position == cursor.position
                        || (position < cursor.position && matches_signal))
            }
            None => position == cursor.position,
        };
        let valid_decision = response.decision.as_ref().is_none_or(|decision| {
            decision.position <= position
                && decision.position.checked_sub(1).is_some_and(|index| {
                    matches!(
                        request.events.get(index),
                        Some(ReplayEvent::Close { at_ms, .. }) if *at_ms == decision.at_ms
                    )
                })
        });
        if !valid_position || !valid_decision {
            return Err("Settlement returned an invalid replay position.".into());
        }
        Ok(Settlement {
            account: response.account.ok_or("Missing replay account.")?,
            decision: response.decision,
            position,
        })
    }

    fn commit_cursor(&mut self, cursor: Cursor) -> Result<ReplaySnapshot, String> {
        let runs_account = self.timeline.strategy.is_some() || !self.orders.is_empty();
        if runs_account && cursor.position > 0 && cursor.position != self.cursor.position {
            let result = self.settle(cursor, None)?;
            self.account = result.account;
            self.decision = result.decision;
        }
        self.cursor = cursor;
        Ok(self.changed())
    }

    fn advance_playback(
        &mut self,
        mut cursor: Cursor,
        now: Instant,
        pause_requested: bool,
    ) -> Result<ReplaySnapshot, String> {
        let signal_breakpoint = matches!(
            cursor.playback.and_then(|playback| playback.breakpoint),
            Some(Breakpoint::Signal)
        );
        cursor.advance(&self.timeline, now);
        if pause_requested {
            cursor.playback = None;
        }
        if signal_breakpoint && cursor.position > self.cursor.position {
            let result = self.settle(cursor, Some(self.cursor.position))?;
            if signal_at(result.decision.as_ref(), result.position) {
                cursor.stop_at(Breakpoint::Signal, result.position, &self.timeline.events);
            }
            self.account = result.account;
            self.decision = result.decision;
            self.cursor = cursor;
            return Ok(self.changed());
        }
        self.commit_cursor(cursor)
    }

    fn snapshot(&self) -> ReplaySnapshot {
        let timeline = &self.timeline;
        let recent_start = self.cursor.position.saturating_sub(RECENT_EVENTS);
        let complete = self.cursor.position == timeline.events.len();
        ReplaySnapshot {
            generation: self.generation,
            revision: self.revision,
            dataset_id: timeline.dataset_id.clone(),
            instrument: timeline.instrument.clone(),
            venue: timeline.venue.clone(),
            timeframe_ms: timeline.timeframe_ms,
            more: complete && timeline.more,
            position: self.cursor.position,
            complete,
            event: self
                .cursor
                .position
                .checked_sub(1)
                .and_then(|index| timeline.events.get(index))
                .cloned(),
            clock_ms: self.cursor.clock_ms,
            playing: self.cursor.playback.is_some(),
            breakpoint_hit: self.cursor.breakpoint_hit,
            account: self.account.clone(),
            strategy: timeline.strategy.as_ref().map(|strategy| StrategyIdentity {
                id: strategy.id.clone(),
                name: strategy.name.clone(),
            }),
            decision: self.decision.clone(),
            recent: timeline.events[recent_start..self.cursor.position]
                .iter()
                .enumerate()
                .map(|(index, event)| ObservedEvent {
                    position: recent_start + index + 1,
                    event: event.clone(),
                })
                .collect(),
        }
    }

    fn changed(&mut self) -> ReplaySnapshot {
        self.revision = self.revision.wrapping_add(1);
        self.snapshot()
    }
}

fn signal_at(decision: Option<&StrategyDecision>, position: usize) -> bool {
    decision.is_some_and(|decision| {
        decision.position == position && matches!(decision.action.as_str(), "buy" | "sell")
    })
}

#[derive(Default)]
pub struct HistoricalReplay {
    generation: u32,
    session: Option<Session>,
}

impl HistoricalReplay {
    pub fn reserve(&mut self) -> u32 {
        self.generation = self.generation.wrapping_add(1);
        self.generation
    }

    pub fn install(
        &mut self,
        generation: u32,
        timeline: ReplayTimeline,
        python: PathBuf,
    ) -> Result<ReplaySnapshot, String> {
        let session = self.prepare_session(generation, timeline, python)?;
        let snapshot = session.snapshot();
        self.session = Some(session);
        Ok(snapshot)
    }

    fn prepare_session(
        &self,
        generation: u32,
        timeline: ReplayTimeline,
        python: PathBuf,
    ) -> Result<Session, String> {
        if generation != self.generation {
            return Err("A newer replay request is active.".into());
        }
        if timeline.instrument != timeline.instrument_spec.instrument_id
            || timeline.venue != timeline.instrument_spec.venue
            || timeline.start_ms > MAX_SAFE_TIMESTAMP
            || timeline.timeframe_ms == 0
            || timeline.events.is_empty()
            || timeline.events.len() > MAX_EVENTS
            || timeline.events.iter().any(|event| !event.valid())
            || timeline
                .events
                .windows(2)
                .any(|events| events[0].ordering_key() >= events[1].ordering_key())
        {
            return Err("Historical replay timeline failed validation.".into());
        }
        Ok(Session {
            generation,
            revision: 0,
            cursor: Cursor::default(),
            account: ReplayAccount::initial(&timeline),
            decision: None,
            timeline,
            python,
            source_checkpoint: None,
            orders: Vec::new(),
        })
    }

    fn session(&mut self, generation: u32) -> Result<&mut Session, String> {
        self.session
            .as_mut()
            .filter(|session| session.generation == generation)
            .ok_or_else(|| "This historical replay is no longer active.".into())
    }

    pub fn submit(
        &mut self,
        generation: u32,
        revision: u32,
        side: OrderSide,
        quantity: String,
    ) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        let cursor = session.cursor;
        if session.timeline.strategy.is_some() {
            return Err("Start a manual replay window to place orders.".into());
        }
        if revision != session.revision {
            return Err("The replay changed. Review the current event before submitting.".into());
        }
        if cursor.playback.is_some() || cursor.position == session.timeline.events.len() {
            return Err("Pause an active replay window before placing an order.".into());
        }
        let at_ms = cursor
            .clock_ms
            .ok_or("Observe a market event before placing an order.")?;
        if quantity.len() > MAX_ORDER_QUANTITY_BYTES {
            return Err("Enter a positive base quantity with up to eight decimal places.".into());
        }
        session.orders.push(Submission {
            position: cursor.position,
            at_ms,
            side,
            quantity,
        });
        match session.settle(cursor, None) {
            Ok(result) => session.account = result.account,
            Err(error) => {
                session.orders.pop();
                return Err(error);
            }
        }
        Ok(session.changed())
    }

    pub fn step(&mut self, generation: u32, restart: bool) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        if restart {
            session.orders.clear();
            session.account = ReplayAccount::initial(&session.timeline);
            session.decision = None;
            return session.commit_cursor(Cursor::default());
        }
        let mut cursor = session.cursor;
        if cursor.playback.is_some() {
            return Err("Pause playback before stepping.".into());
        }
        if let Some(event) = session.timeline.events.get(cursor.position) {
            cursor.position += 1;
            cursor.breakpoint_hit = None;
            cursor.clock_ms = Some(event.at_ms());
        }
        session.commit_cursor(cursor)
    }

    pub fn step_signal(&mut self, generation: u32) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        if session.timeline.strategy.is_none() {
            return Err("Choose a strategy before stepping to a signal.".into());
        }
        if session.cursor.playback.is_some() {
            return Err("Pause playback before stepping to a signal.".into());
        }
        let events = &session.timeline.events;
        let current = session.cursor.position;
        if current == events.len() {
            return Ok(session.snapshot());
        }
        let end = Cursor {
            position: events.len(),
            clock_ms: events.last().map(ReplayEvent::at_ms),
            ..Cursor::default()
        };
        let result = session.settle(end, Some(current))?;
        session.cursor.position = result.position;
        session.cursor.breakpoint_hit = None;
        session.cursor.clock_ms = Some(events[result.position - 1].at_ms());
        session.account = result.account;
        session.decision = result.decision;
        Ok(session.changed())
    }

    pub fn play_at(
        &mut self,
        generation: u32,
        rate: u8,
        breakpoint: Option<Breakpoint>,
        now: Instant,
    ) -> Result<ReplaySnapshot, String> {
        if !matches!(rate, 1 | 2 | 4 | 8) {
            return Err("Unsupported replay speed.".into());
        }
        let session = self.session(generation)?;
        let mut cursor = session.cursor;
        if cursor.playback.is_none() && cursor.position < session.timeline.events.len() {
            match breakpoint {
                Some(Breakpoint::Event { position })
                    if position <= cursor.position || position > MAX_EVENTS =>
                {
                    return Err("Choose a future event number from this window.".into());
                }
                Some(Breakpoint::Signal) if session.timeline.strategy.is_none() => {
                    return Err("Choose a strategy before using a signal breakpoint.".into());
                }
                _ => {}
            }
            cursor.breakpoint_hit = None;
            cursor.playback = Some(Playback {
                start: now,
                start_ms: cursor
                    .clock_ms
                    .unwrap_or(session.timeline.events[0].at_ms()),
                rate,
                breakpoint,
            });
        }
        session.advance_playback(cursor, now, false)
    }

    pub fn tick_at(&mut self, generation: u32, now: Instant) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        if session.cursor.playback.is_none() {
            return Ok(session.snapshot());
        }
        session.advance_playback(session.cursor, now, false)
    }

    pub fn pause_at(&mut self, generation: u32, now: Instant) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        session.advance_playback(session.cursor, now, true)
    }

    pub fn visible_candles(
        &self,
        generation: u32,
        position: usize,
    ) -> Result<Vec<ObservedCandle>, String> {
        let session = self
            .session
            .as_ref()
            .filter(|session| session.generation == generation)
            .ok_or("This historical replay is no longer active.")?;
        if position > session.cursor.position {
            return Err("This replay position has not been observed.".into());
        }
        let mut released: Vec<_> = session.timeline.events[..position]
            .iter()
            .filter_map(|event| match event {
                ReplayEvent::Close { at_ms, candle } => Some((*at_ms, candle)),
                ReplayEvent::Open { .. } => None,
            })
            .collect();
        released.sort_unstable_by_key(|(_, candle)| candle.open_time_ms);
        Ok(
            released[released.len().saturating_sub(MAX_VISIBLE_CANDLES)..]
                .iter()
                .map(|&(available_ms, candle)| ObservedCandle {
                    available_ms,
                    candle: candle.clone(),
                })
                .collect(),
        )
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    fn timeline() -> ReplayTimeline {
        serde_json::from_value(serde_json::json!({
            "startMs": 0, "datasetId": "a".repeat(64), "instrument": "BTCUSDT", "venue": "binance",
            "timeframeMs": 60000, "more": false, "initialCash": "10000",
            "instrumentSpec": {
                "version": 1, "kind": "instrument", "marketType": "spot",
                "instrumentId": "BTCUSDT", "venue": "binance", "baseAsset": "BTC",
                "quoteAsset": "USDT", "priceTick": "0.01", "quantityStep": "0.00001"
            },
            "events": [
                {"kind":"open","atMs":0,"price":"100"},
                {"kind":"close","atMs":60000,"candle":{
                    "openTimeMs":0,"closeTimeMs":60000,"open":"100","high":"140","low":"100","close":"130","volume":"1"
                }}
            ],
        }))
        .unwrap()
    }

    #[test]
    fn manual_account_follows_the_cursor_and_restarts_atomically() {
        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        let mut timeline = timeline();
        for (at_ms, price) in [(60_000, "120"), (120_000, "130"), (180_000, "140")] {
            timeline.events.push(ReplayEvent::Open {
                at_ms,
                price: price.into(),
            });
        }
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        let start = runtime
            .install(generation, timeline, python.into())
            .unwrap();
        assert!(
            runtime
                .submit(generation, start.revision, OrderSide::Buy, "1".into())
                .is_err()
        );
        let open = runtime.step(generation, false).unwrap();
        assert!(
            runtime
                .submit(generation, start.revision, OrderSide::Buy, "1".into())
                .is_err()
        );
        assert!(
            runtime
                .submit(generation, open.revision, OrderSide::Buy, "0".into())
                .is_err()
        );
        let pending = runtime
            .submit(generation, open.revision, OrderSide::Buy, "2".into())
            .unwrap();
        assert!(
            runtime
                .submit(generation, pending.revision, OrderSide::Buy, "1".into())
                .is_err()
        );
        assert_eq!(pending.account.cash, "10000");
        assert!(pending.account.fills.is_empty());
        assert_eq!(pending.account.cost_basis, "0");

        let close = runtime.step(generation, false).unwrap();
        assert!(close.account.fills.is_empty());
        let now = Instant::now();
        let playing = runtime.play_at(generation, 1, None, now).unwrap();
        assert_eq!(playing.account.cash, "9760");
        assert_eq!(playing.account.fills[0].price, "120");
        assert_eq!(playing.account.fills[0].gross, "240");
        assert_eq!(playing.account.fills[0].reference, "120");
        assert_eq!(playing.account.cost_basis, "240");
        assert!(
            runtime
                .submit(generation, playing.revision, OrderSide::Sell, "1".into())
                .is_err()
        );
        let paused = runtime.pause_at(generation, now).unwrap();
        let pending_sale = runtime
            .submit(generation, paused.revision, OrderSide::Sell, "3".into())
            .unwrap();
        assert_eq!(pending_sale.account.quantity, "2");
        let rejected = runtime.step(generation, false).unwrap();
        assert_eq!(rejected.account.orders[1].status, OrderStatus::Rejected);
        assert_eq!(rejected.account.quantity, "2");

        let rewound = runtime.step(generation, true).unwrap();
        assert_eq!(rewound.account.cash, "10000");
        assert_eq!(rewound.account.quantity, "0");
        assert!(rewound.account.orders.is_empty());
        assert!(rewound.account.fills.is_empty());
    }

    #[test]
    fn strategy_decides_only_at_a_released_close_and_rewinds() {
        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        let mut timeline = timeline();
        timeline.strategy = Some(ReplayStrategy {
            id: "buy-hold".into(),
            name: "Buy and hold".into(),
            definition: None,
        });
        timeline.events.push(ReplayEvent::Open {
            at_ms: 60_000,
            price: "125".into(),
        });
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, python.into())
            .unwrap();
        let opened = runtime.step(generation, false).unwrap();
        assert!(opened.decision.is_none());
        assert!(
            runtime
                .submit(generation, opened.revision, OrderSide::Buy, "1".into())
                .is_err()
        );
        let closed = runtime.step(generation, false).unwrap();
        assert_eq!(closed.decision.unwrap().position, 2);
        assert_eq!(closed.account.orders[0].status, OrderStatus::Pending);
        assert!(closed.account.fills.is_empty());
        let filled = runtime.step(generation, false).unwrap();
        assert_eq!(filled.account.fills[0].price, "125");
        let rewound = runtime.step(generation, true).unwrap();
        assert!(rewound.decision.is_none());
        assert_eq!(rewound.account.order_count, 0);
        assert_eq!(rewound.account.cash, "10000");
        assert_eq!(rewound.strategy.unwrap().id, "buy-hold");
    }

    #[test]
    fn signal_step_commits_only_through_the_trigger_and_keeps_event_step_available() {
        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline(), PathBuf::new())
            .unwrap();
        assert!(runtime.step_signal(generation).is_err());
        let mut timeline = timeline();
        timeline.strategy = Some(ReplayStrategy {
            id: "buy-hold".into(),
            name: "Buy and hold".into(),
            definition: None,
        });
        timeline.events.push(ReplayEvent::Open {
            at_ms: 60_000,
            price: "125".into(),
        });
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, python.into())
            .unwrap();
        let now = Instant::now();
        runtime.play_at(generation, 1, None, now).unwrap();
        assert!(runtime.step_signal(generation).is_err());
        runtime.pause_at(generation, now).unwrap();

        let signal = runtime.step_signal(generation).unwrap();
        assert_eq!(signal.position, 2);
        assert_eq!(signal.clock_ms, Some(60_000));
        assert!(!signal.playing);
        assert_eq!(signal.account.orders[0].status, OrderStatus::Pending);
        assert!(signal.account.fills.is_empty());
        assert!(runtime.visible_candles(generation, 3).is_err());
        let next = runtime.step(generation, false).unwrap();
        assert_eq!(next.position, 3);
        assert_eq!(next.account.fills[0].price, "125");
        runtime.step(generation, true).unwrap();
        runtime.step_signal(generation).unwrap();
        let end = runtime.step_signal(generation).unwrap();
        assert!(end.complete);
        assert_eq!(end.position, 3);
        assert_eq!(end.account.fills.len(), 1);
    }

    #[test]
    fn snapshots_expose_only_the_active_event_and_can_rewind() {
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        let initial = runtime
            .install(generation, timeline(), PathBuf::new())
            .unwrap();
        assert!(initial.event.is_none());
        let opened = serde_json::to_value(runtime.step(generation, false).unwrap()).unwrap();
        assert_eq!(
            opened["event"],
            serde_json::json!({"kind":"open","atMs":0,"price":"100"})
        );
        assert!(matches!(
            runtime.step(generation, false).unwrap().event,
            Some(ReplayEvent::Close { .. })
        ));
        assert!(runtime.step(generation, true).unwrap().event.is_none());
    }

    #[test]
    fn late_preparation_cannot_replace_a_newer_session() {
        let mut runtime = HistoricalReplay::default();
        let stale = runtime.reserve();
        let current = runtime.reserve();
        assert!(runtime.install(stale, timeline(), PathBuf::new()).is_err());
        runtime
            .install(current, timeline(), PathBuf::new())
            .unwrap();
        assert!(runtime.step(stale, false).is_err());
    }

    #[test]
    fn playback_uses_a_monotonic_clock_and_pause_does_not_skip_events() {
        use std::time::{Duration, Instant};

        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline(), PathBuf::new())
            .unwrap();
        let now = Instant::now();
        let opened = runtime.play_at(generation, 1, None, now).unwrap();
        assert_eq!(opened.position, 1);
        assert!(opened.playing);
        assert!(runtime.step(generation, false).is_err());
        let first_half = runtime
            .tick_at(generation, now + Duration::from_millis(500))
            .unwrap();
        assert_eq!(first_half.clock_ms, Some(30000));
        assert_eq!(first_half.position, 1);

        let paused = runtime
            .pause_at(generation, now + Duration::from_millis(600))
            .unwrap();
        assert!(!paused.playing);
        assert_eq!(paused.clock_ms, Some(36000));
        let later = now + Duration::from_millis(1600);
        assert_eq!(
            runtime.tick_at(generation, later).unwrap().clock_ms,
            Some(36000)
        );
        assert!(runtime.play_at(generation, 0, None, later).is_err());
        assert_eq!(
            runtime
                .play_at(generation, 2, None, later)
                .unwrap()
                .position,
            1
        );

        let closed = runtime
            .tick_at(generation, later + Duration::from_millis(200))
            .unwrap();
        assert_eq!(closed.position, 2);
        assert_eq!(closed.clock_ms, Some(60000));
        assert!(!closed.playing);
        assert_eq!(closed.recent.len(), 2);
    }

    #[test]
    fn playback_breakpoints_preserve_same_timestamp_order_and_resume() {
        use std::time::Duration;

        let mut timeline = timeline();
        timeline.events.push(ReplayEvent::Open {
            at_ms: 60_000,
            price: "125".into(),
        });
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, PathBuf::new())
            .unwrap();
        let now = Instant::now();
        assert!(
            runtime
                .play_at(generation, 8, Some(Breakpoint::Signal), now)
                .is_err()
        );
        assert!(
            runtime
                .play_at(generation, 8, Some(Breakpoint::Event { position: 0 }), now)
                .is_err()
        );
        let opened = runtime
            .play_at(generation, 8, Some(Breakpoint::Close), now)
            .unwrap();
        assert_eq!(opened.position, 1);
        assert!(opened.playing);
        let close = runtime
            .tick_at(generation, now + Duration::from_secs(1))
            .unwrap();
        assert_eq!(close.position, 2);
        assert_eq!(close.clock_ms, Some(60_000));
        assert!(!close.playing);
        assert!(matches!(close.breakpoint_hit, Some(Breakpoint::Close)));
        assert!(runtime.visible_candles(generation, 3).is_err());
        assert_eq!(
            runtime
                .tick_at(generation, now + Duration::from_secs(2))
                .unwrap()
                .position,
            2
        );

        let open = runtime
            .play_at(generation, 1, Some(Breakpoint::Event { position: 3 }), now)
            .unwrap();
        assert_eq!(open.position, 3);
        assert!(open.complete);
        assert!(matches!(
            open.breakpoint_hit,
            Some(Breakpoint::Event { position: 3 })
        ));
        let reset = runtime.step(generation, true).unwrap();
        assert!(reset.breakpoint_hit.is_none());
        let open = runtime
            .play_at(generation, 1, Some(Breakpoint::Open), now)
            .unwrap();
        assert_eq!(open.position, 1);
        assert!(matches!(open.breakpoint_hit, Some(Breakpoint::Open)));
    }

    #[test]
    fn signal_breakpoint_keeps_the_strategy_order_pending_until_resume() {
        use std::time::Duration;

        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        let mut timeline = timeline();
        timeline.strategy = Some(ReplayStrategy {
            id: "buy-hold".into(),
            name: "Buy and hold".into(),
            definition: None,
        });
        timeline.events.push(ReplayEvent::Open {
            at_ms: 60_000,
            price: "125".into(),
        });
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, python.into())
            .unwrap();
        let now = Instant::now();
        assert!(
            runtime
                .play_at(generation, 8, Some(Breakpoint::Signal), now)
                .unwrap()
                .playing
        );
        let stopped = runtime
            .tick_at(generation, now + Duration::from_secs(1))
            .unwrap();
        assert_eq!(stopped.position, 2);
        assert!(matches!(stopped.breakpoint_hit, Some(Breakpoint::Signal)));
        assert_eq!(stopped.account.orders[0].status, OrderStatus::Pending);
        assert!(stopped.account.fills.is_empty());
        let continued = runtime
            .play_at(generation, 8, Some(Breakpoint::Signal), now)
            .unwrap();
        assert!(continued.complete);
        assert!(continued.breakpoint_hit.is_none());
        assert_eq!(continued.account.fills[0].price, "125");
    }

    #[test]
    fn a_named_checkpoint_reopens_with_pending_orders_and_the_observed_cursor() {
        use crate::catalog::Catalog;

        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        fn session_timeline() -> ReplayTimeline {
            let mut timeline = timeline();
            timeline.events.push(ReplayEvent::Open {
                at_ms: 60_000,
                price: "125".into(),
            });
            timeline
        }

        let directory = tempfile::tempdir().unwrap();
        let root = directory.path().join("private");
        let catalog = Catalog::open(&root).unwrap();
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, session_timeline(), PathBuf::from(&python))
            .unwrap();
        let open = runtime.step(generation, false).unwrap();
        runtime
            .submit(generation, open.revision, OrderSide::Buy, "2".into())
            .unwrap();
        let saved = runtime
            .save_session(&catalog, generation, "Pending entry")
            .unwrap();
        assert_eq!(saved.position, 1);
        drop(catalog);
        drop(runtime);

        let catalog = Catalog::open(&root).unwrap();
        assert_eq!(
            saved::list(&catalog, None).unwrap()[0].name,
            "Pending entry"
        );
        let checkpoint = saved::read(&catalog, saved.id).unwrap();
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        let restored = runtime
            .restore(
                generation,
                session_timeline(),
                PathBuf::from(&python),
                checkpoint,
            )
            .unwrap();
        assert_eq!(restored.position, 1);
        assert_eq!(restored.clock_ms, Some(0));
        assert!(!restored.playing);
        assert_eq!(restored.account.orders[0].status, OrderStatus::Pending);
        assert!(runtime.visible_candles(generation, 2).is_err());
        let now = Instant::now();
        runtime.play_at(generation, 1, None, now).unwrap();
        assert!(
            runtime
                .save_session(&catalog, generation, "Playing")
                .is_err()
        );
        runtime.pause_at(generation, now).unwrap();
        assert!(
            runtime
                .step(generation, false)
                .unwrap()
                .account
                .fills
                .is_empty()
        );
        let result = runtime.step(generation, false).unwrap();
        assert!(result.complete);
        assert_eq!(result.account.fills[0].price, "125");

        let mut wrong = saved::read(&catalog, saved.id).unwrap();
        wrong.dataset_id = "b".repeat(64);
        let rejected = runtime.reserve();
        assert!(
            runtime
                .restore(rejected, session_timeline(), PathBuf::from(python), wrong)
                .is_err()
        );
        assert!(runtime.step(generation, false).unwrap().complete);
    }

    #[test]
    fn replay_branches_keep_the_source_checkpoint_independent() {
        use crate::catalog::Catalog;

        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        fn session_timeline() -> ReplayTimeline {
            let mut timeline = timeline();
            timeline.events.push(ReplayEvent::Open {
                at_ms: 60_000,
                price: "125".into(),
            });
            timeline
        }

        let directory = tempfile::tempdir().unwrap();
        let catalog = Catalog::open(&directory.path().join("private")).unwrap();
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, session_timeline(), PathBuf::from(&python))
            .unwrap();
        runtime.step(generation, false).unwrap();
        let original = runtime
            .save_session(&catalog, generation, "Original")
            .unwrap();
        assert!(saved::branch(&catalog, 999, "Missing source").is_err());
        let branch = saved::branch(&catalog, original.id, "Alternative").unwrap();
        assert_eq!(branch.parent_id, Some(original.id));
        assert_eq!(branch.position, original.position);

        let generation = runtime.reserve();
        let checkpoint = saved::read(&catalog, branch.id).unwrap();
        let forked = runtime
            .restore(
                generation,
                session_timeline(),
                PathBuf::from(&python),
                checkpoint,
            )
            .unwrap();
        runtime
            .submit(generation, forked.revision, OrderSide::Buy, "2".into())
            .unwrap();
        runtime.step(generation, false).unwrap();
        let filled = runtime.step(generation, false).unwrap();
        assert_eq!(filled.account.quantity, "2");
        let continued = runtime
            .save_session(&catalog, generation, "Alternative result")
            .unwrap();
        assert_eq!(continued.parent_id, Some(branch.id));

        let generation = runtime.reserve();
        let checkpoint = saved::read(&catalog, original.id).unwrap();
        let source = runtime
            .restore(
                generation,
                session_timeline(),
                PathBuf::from(python),
                checkpoint,
            )
            .unwrap();
        assert_eq!(source.position, 1);
        assert!(source.account.orders.is_empty());
        assert_eq!(source.account.quantity, "0");
        assert_eq!(saved::list(&catalog, None).unwrap().len(), 3);
    }

    #[test]
    fn saved_manual_and_strategy_activity_compare_only_on_matching_observations() {
        use crate::catalog::Catalog;

        let Some(python) = std::env::var_os("QUANTA_TEST_PYTHON") else {
            return;
        };
        fn session_timeline(strategy: bool) -> ReplayTimeline {
            let mut timeline = timeline();
            timeline.events.push(ReplayEvent::Open {
                at_ms: 60_000,
                price: "125".into(),
            });
            timeline.strategy = strategy.then(|| ReplayStrategy {
                id: "buy-hold".into(),
                name: "Buy and hold".into(),
                definition: None,
            });
            timeline
        }

        let directory = tempfile::tempdir().unwrap();
        let catalog = Catalog::open(&directory.path().join("private")).unwrap();
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, session_timeline(false), PathBuf::from(&python))
            .unwrap();
        runtime.step(generation, false).unwrap();
        let early = runtime.save_session(&catalog, generation, "Early").unwrap();
        runtime.step(generation, false).unwrap();
        runtime.step(generation, false).unwrap();
        let manual = runtime
            .save_session(&catalog, generation, "Manual")
            .unwrap();

        let generation = runtime.reserve();
        runtime
            .install(generation, session_timeline(true), PathBuf::from(&python))
            .unwrap();
        runtime.step_signal(generation).unwrap();
        runtime.step(generation, false).unwrap();
        let strategy = runtime
            .save_session(&catalog, generation, "Strategy")
            .unwrap();
        assert!(saved::read_comparison(&catalog, early.id, strategy.id).is_err());
        assert!(saved::read_comparison(&catalog, strategy.id, manual.id).is_err());
        let pair = saved::read_comparison(&catalog, manual.id, strategy.id).unwrap();
        let comparison = pair
            .restore(
                session_timeline(false),
                session_timeline(true),
                PathBuf::from(python),
            )
            .unwrap();
        assert_eq!(comparison.manual.position, 3);
        assert_eq!(comparison.manual.account.cash, "10000");
        assert_eq!(comparison.strategy.account.cash, "0");
        assert_eq!(comparison.strategy.account.fills[0].price, "125");
        assert_eq!(runtime.step(generation, false).unwrap().position, 3);
    }

    #[test]
    fn a_backlog_keeps_event_order_and_limits_the_observed_window() {
        use std::time::Duration;

        let mut timeline = timeline();
        timeline.events = (0..250)
            .map(|at_ms| ReplayEvent::Open {
                at_ms,
                price: at_ms.to_string(),
            })
            .collect();
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, PathBuf::new())
            .unwrap();
        let now = Instant::now();
        let initial = runtime.play_at(generation, 1, None, now).unwrap();
        let due = now + Duration::from_secs(1);
        let first = runtime.tick_at(generation, due).unwrap();
        assert_eq!((first.position, first.clock_ms), (129, Some(128)));
        assert_eq!(first.recent.len(), 16);
        assert_eq!(first.recent[0].position, 114);
        assert!(first.revision > initial.revision);
        let last = runtime.tick_at(generation, due).unwrap();
        assert_eq!((last.position, last.clock_ms), (250, Some(249)));
        assert_eq!(last.recent[15].event.at_ms(), 249);
        assert!(!last.playing);
    }

    #[test]
    fn candle_view_follows_observation_even_when_source_opens_are_out_of_order() {
        let mut timeline = timeline();
        let ReplayEvent::Close { mut candle, .. } = timeline.events.remove(1) else {
            panic!("fixture requires a close");
        };
        let mut delayed = candle.clone();
        delayed.high = "901".into();
        delayed.volume = "671".into();
        candle.open_time_ms = 60_000;
        candle.close_time_ms = 120_000;
        timeline.events.extend([
            ReplayEvent::Open {
                at_ms: 60_000,
                price: "125".into(),
            },
            ReplayEvent::Close {
                at_ms: 120_000,
                candle,
            },
            ReplayEvent::Close {
                at_ms: 180_000,
                candle: delayed,
            },
        ]);
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime
            .install(generation, timeline, PathBuf::new())
            .unwrap();
        assert!(runtime.visible_candles(generation, 1).is_err());
        assert!(runtime.visible_candles(generation, 0).unwrap().is_empty());
        for _ in 0..3 {
            runtime.step(generation, false).unwrap();
        }
        let visible = runtime.visible_candles(generation, 3).unwrap();
        assert_eq!(visible.len(), 1);
        assert_eq!(visible[0].candle.open_time_ms, 60_000);
        let market = serde_json::to_string(&visible).unwrap();
        assert!(!market.contains("901"));
        assert!(!market.contains("671"));
        assert!(runtime.visible_candles(generation, 4).is_err());

        runtime.step(generation, false).unwrap();
        let visible = runtime.visible_candles(generation, 4).unwrap();
        assert_eq!(visible.len(), 2);
        assert_eq!(visible[0].available_ms, 180_000);
        assert_eq!(visible[0].candle.high, "901");
        assert_eq!(visible[1].available_ms, 120_000);
        assert_eq!(runtime.visible_candles(generation, 3).unwrap().len(), 1);

        runtime.step(generation, true).unwrap();
        assert!(runtime.visible_candles(generation, 4).is_err());
        assert!(runtime.visible_candles(generation, 0).unwrap().is_empty());
    }

    #[test]
    fn snapshots_withhold_completion_metadata_and_reject_open_before_tied_close() {
        let open = ReplayEvent::Open {
            at_ms: 60_000,
            price: "125".into(),
        };
        let mut invalid = timeline();
        invalid.events.insert(1, open.clone());
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        assert!(
            runtime
                .install(generation, invalid, PathBuf::new())
                .is_err()
        );
        let mut valid = timeline();
        valid.more = true;
        valid.events.push(open);
        let start =
            serde_json::to_value(runtime.install(generation, valid, PathBuf::new()).unwrap())
                .unwrap();
        assert!(start.get("total").is_none());
        assert_eq!(start["more"], false);
        assert_eq!(start["complete"], false);
        assert_eq!(start["recent"], serde_json::json!([]));
        for _ in 0..2 {
            assert!(!runtime.step(generation, false).unwrap().more);
        }
        let end = runtime.step(generation, false).unwrap();
        assert!(end.more);
        assert!(end.complete);
    }
}
