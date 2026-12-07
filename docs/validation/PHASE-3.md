# Research Engine validation

## P3-01 — Simulation clock and events

All 42 network-isolated Python tests passed. Delayed closes arrived at their availability time, same-time closes preceded opens, equal-time closes retained source order and gaps emitted no events. Duplicate, unordered and incomplete inputs failed.

## P3-02 — Strategy runtime interface

All 44 offline research tests passed. A trusted fixture returned an exact-sized buy, an unsized sell and abstention. Future history failed before invoking the strategy. Invalid return types, zero, negative, floating-point and nonfinite quantities were rejected.
