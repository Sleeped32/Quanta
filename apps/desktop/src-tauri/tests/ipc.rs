use quanta_desktop_host::ipc::Message;
use serde_json::Value;

#[test]
fn shared_examples() {
    let cases: Vec<Value> = serde_json::from_str(include_str!(
        "../../../../packages/contracts/fixtures/ipc-v1.json"
    ))
    .unwrap();

    for case in cases {
        let name = case["name"].as_str().unwrap();
        let wire = &case["message"];
        let parsed = serde_json::from_value::<Message>(wire.clone());
        if case["valid"].as_bool().unwrap() {
            assert_eq!(
                serde_json::to_value(parsed.unwrap_or_else(|error| panic!("{name}: {error}")))
                    .unwrap(),
                *case.get("canonical").unwrap_or(wire),
                "{name}"
            );
        } else {
            assert!(parsed.is_err(), "{name} was accepted");
        }
    }
}
