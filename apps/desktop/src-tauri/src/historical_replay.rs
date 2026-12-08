//! Native-owned cursor over verified, availability-ordered historical events.

use serde::{Deserialize, Serialize};
use std::time::Instant;

const MAX_EVENTS: usize = 20_000;
const MAX_EVENTS_PER_TICK: usize = 128;
const RECENT_EVENTS: usize = 16;
const MAX_VISIBLE_CANDLES: usize = 240;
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
    instrument: String,
    venue: String,
    timeframe_ms: u64,
    more: bool,
    events: Vec<ReplayEvent>,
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
    recent: Vec<ObservedEvent>,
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

struct Playback {
    start: Instant,
    start_ms: u64,
    rate: u8,
}

struct Session {
    generation: u32,
    revision: u32,
    position: usize,
    clock_ms: Option<u64>,
    playback: Option<Playback>,
    timeline: ReplayTimeline,
}

impl Session {
    fn advance(&mut self, now: Instant) {
        let Some(playback) = &self.playback else {
            return;
        };
        let scaled_nanos = now
            .saturating_duration_since(playback.start)
            .as_nanos()
            .saturating_mul(u128::from(self.timeline.timeframe_ms) * u128::from(playback.rate));
        let target = (u128::from(playback.start_ms) + scaled_nanos / 1_000_000_000)
            .min(u128::from(MAX_SAFE_TIMESTAMP)) as u64;
        let events = &self.timeline.events;
        let due = events[self.position..].partition_point(|event| event.at_ms() <= target);
        self.position += due.min(MAX_EVENTS_PER_TICK);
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

    fn snapshot(&self) -> ReplaySnapshot {
        let timeline = &self.timeline;
        let recent_start = self.position.saturating_sub(RECENT_EVENTS);
        let complete = self.position == timeline.events.len();
        ReplaySnapshot {
            generation: self.generation,
            revision: self.revision,
            dataset_id: timeline.dataset_id.clone(),
            instrument: timeline.instrument.clone(),
            venue: timeline.venue.clone(),
            timeframe_ms: timeline.timeframe_ms,
            more: complete && timeline.more,
            position: self.position,
            complete,
            event: self
                .position
                .checked_sub(1)
                .and_then(|index| timeline.events.get(index))
                .cloned(),
            clock_ms: self.clock_ms,
            playing: self.playback.is_some(),
            recent: timeline.events[recent_start..self.position]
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
    ) -> Result<ReplaySnapshot, String> {
        if generation != self.generation {
            return Err("A newer replay request is active.".into());
        }
        if timeline.timeframe_ms == 0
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
        let session = Session {
            generation,
            revision: 0,
            position: 0,
            clock_ms: None,
            playback: None,
            timeline,
        };
        let snapshot = session.snapshot();
        self.session = Some(session);
        Ok(snapshot)
    }

    fn session(&mut self, generation: u32) -> Result<&mut Session, String> {
        self.session
            .as_mut()
            .filter(|session| session.generation == generation)
            .ok_or_else(|| "This historical replay is no longer active.".into())
    }

    pub fn step(&mut self, generation: u32, restart: bool) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        if restart {
            session.position = 0;
            session.clock_ms = None;
            session.playback = None;
        } else if session.playback.is_some() {
            return Err("Pause playback before stepping.".into());
        } else if let Some(event) = session.timeline.events.get(session.position) {
            session.position += 1;
            session.clock_ms = Some(event.at_ms());
        }
        Ok(session.changed())
    }

    pub fn play_at(
        &mut self,
        generation: u32,
        rate: u8,
        now: Instant,
    ) -> Result<ReplaySnapshot, String> {
        if !matches!(rate, 1 | 2 | 4 | 8) {
            return Err("Unsupported replay speed.".into());
        }
        let session = self.session(generation)?;
        if session.playback.is_none() && session.position < session.timeline.events.len() {
            session.playback = Some(Playback {
                start: now,
                start_ms: session
                    .clock_ms
                    .unwrap_or(session.timeline.events[0].at_ms()),
                rate,
            });
        }
        session.advance(now);
        Ok(session.changed())
    }

    pub fn tick_at(&mut self, generation: u32, now: Instant) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        session.advance(now);
        Ok(session.changed())
    }

    pub fn pause_at(&mut self, generation: u32, now: Instant) -> Result<ReplaySnapshot, String> {
        let session = self.session(generation)?;
        session.advance(now);
        session.playback = None;
        Ok(session.changed())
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
        if position > session.position {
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
            "datasetId": "a".repeat(64), "instrument": "BTCUSDT", "venue": "binance",
            "timeframeMs": 60000, "more": false,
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
    fn snapshots_expose_only_the_active_event_and_can_rewind() {
        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        let initial = runtime.install(generation, timeline()).unwrap();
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
        assert!(runtime.install(stale, timeline()).is_err());
        runtime.install(current, timeline()).unwrap();
        assert!(runtime.step(stale, false).is_err());
    }

    #[test]
    fn playback_uses_a_monotonic_clock_and_pause_does_not_skip_events() {
        use std::time::{Duration, Instant};

        let mut runtime = HistoricalReplay::default();
        let generation = runtime.reserve();
        runtime.install(generation, timeline()).unwrap();
        let now = Instant::now();
        let opened = runtime.play_at(generation, 1, now).unwrap();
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
        assert!(runtime.play_at(generation, 0, later).is_err());
        assert_eq!(runtime.play_at(generation, 2, later).unwrap().position, 1);

        let closed = runtime
            .tick_at(generation, later + Duration::from_millis(200))
            .unwrap();
        assert_eq!(closed.position, 2);
        assert_eq!(closed.clock_ms, Some(60000));
        assert!(!closed.playing);
        assert_eq!(closed.recent.len(), 2);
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
        runtime.install(generation, timeline).unwrap();
        let now = Instant::now();
        let initial = runtime.play_at(generation, 1, now).unwrap();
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
        runtime.install(generation, timeline).unwrap();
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
        assert!(runtime.install(generation, invalid).is_err());
        let mut valid = timeline();
        valid.more = true;
        valid.events.push(open);
        let start = serde_json::to_value(runtime.install(generation, valid).unwrap()).unwrap();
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
