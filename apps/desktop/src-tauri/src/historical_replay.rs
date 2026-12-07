//! Native-owned cursor over verified, availability-ordered historical events.

use serde::{Deserialize, Serialize};

const MAX_EVENTS: usize = 20_000;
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
    dataset_id: String,
    instrument: String,
    venue: String,
    timeframe_ms: u64,
    more: bool,
    position: usize,
    total: usize,
    event: Option<ReplayEvent>,
}

struct Session {
    generation: u32,
    position: usize,
    timeline: ReplayTimeline,
}

impl Session {
    fn snapshot(&self) -> ReplaySnapshot {
        let timeline = &self.timeline;
        ReplaySnapshot {
            generation: self.generation,
            dataset_id: timeline.dataset_id.clone(),
            instrument: timeline.instrument.clone(),
            venue: timeline.venue.clone(),
            timeframe_ms: timeline.timeframe_ms,
            more: timeline.more,
            position: self.position,
            total: timeline.events.len(),
            event: self
                .position
                .checked_sub(1)
                .and_then(|index| timeline.events.get(index))
                .cloned(),
        }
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
                .any(|events| events[0].at_ms() > events[1].at_ms())
        {
            return Err("Historical replay timeline failed validation.".into());
        }
        let session = Session {
            generation,
            position: 0,
            timeline,
        };
        let snapshot = session.snapshot();
        self.session = Some(session);
        Ok(snapshot)
    }

    pub fn step(&mut self, generation: u32, restart: bool) -> Result<ReplaySnapshot, String> {
        let session = self
            .session
            .as_mut()
            .filter(|session| session.generation == generation)
            .ok_or("This historical replay is no longer active.")?;
        if restart {
            session.position = 0;
        } else if session.position < session.timeline.events.len() {
            session.position += 1;
        }
        Ok(session.snapshot())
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
}
