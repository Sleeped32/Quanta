# Strategy Studio validation

## P4-01 — Canonical structured strategies

The shared P0-12 fixture compiled in production. Reversing node declarations preserved the canonical revision and execution order; changing fixed allocation changed the revision.

## P4-02 — Component registration and discovery

Discovery returned the registered built-in components and detached version, port and parameter metadata. An unregistered component version failed compilation.

## P4-03 — Typed component ports

Numeric indicators rejected a boolean input. Unknown references and node cycles failed before evaluation. The logical conjunction exposed two boolean input ports.

## P4-04 — Component parameter validation

The discovery schema exposed an inclusive period range of 1–512. Boolean and zero periods failed, and the shared valid fixture compiled.

## P4-05 — Logical condition groups

All 60 offline research tests passed. Nested OR and NOT retained an unknown crossover during warm-up and evaluated true once both branches became known.
