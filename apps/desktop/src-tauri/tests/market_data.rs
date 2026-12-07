use quanta_desktop_host::market_data::{MarketRecord, parse_market_record};
use serde_json::Value;

#[test]
fn shared_market_data_examples() {
    let fixtures: Vec<Value> = serde_json::from_str(include_str!(
        "../../../../packages/contracts/fixtures/market-data-v1.json"
    ))
    .unwrap();
    for case in fixtures {
        let name = case["name"].as_str().unwrap();
        let record = &case["record"];
        let valid = case["valid"].as_bool().unwrap();
        let parsed = parse_market_record(record.clone());
        if let Some(context) = case.get("instrument") {
            let (Ok(MarketRecord::Candle(candle)), Ok(MarketRecord::Instrument(instrument))) =
                (&parsed, parse_market_record(context.clone()))
            else {
                panic!("{name}: fixture record or context could not be parsed");
            };
            assert_eq!(candle.validate_for(&instrument).is_ok(), valid, "{name}");
            if !valid {
                continue;
            }
        }
        if valid {
            let expected = case.get("canonical").unwrap_or(record);
            let parsed = parsed.unwrap_or_else(|error| panic!("{name}: {error}"));
            let output = serde_json::to_value(&parsed).unwrap();
            assert_eq!(&output, expected, "{name}");
            assert_eq!(parse_market_record(output).unwrap(), parsed, "{name}");
        } else {
            assert!(parsed.is_err(), "{name} was accepted");
        }
    }
}
