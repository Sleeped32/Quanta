use quanta_desktop_host::go::Role;
use quanta_desktop_host::mentor::{MODEL, Mentor, build_messages};

#[test]
fn mentor_targets_glm_and_adds_only_explicit_fixture_context() {
    assert_eq!(MODEL, "glm-5.3");
    let view = Mentor::default().snapshot().unwrap();
    assert!(view.is_empty());
    let without = build_messages(&view, "Explain fixture code.", false);
    let with = build_messages(&view, "Explain fixture code.", true);
    assert_eq!(without.len(), 2);
    assert!(matches!(without[0].role, Role::System));
    assert!(!without[0].content.contains("85,344"));
    assert!(with[0].content.contains("85,344"));
    assert_eq!(without[1].content, with[1].content);
}
