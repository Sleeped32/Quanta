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

## P4-06 — Reusable composite components

Two named instances of a three-node prior-channel breakout expanded against the same input and returned identical results without mutating the source. Reusing a colliding namespace failed compilation.

## P4-07 — Additional rolling indicators

A two-close rolling high and one-observation lag on [1,4,3,5] retained warm-up and exposed only the preceding channel to the breakout predicate.

## P4-08 — Signal and filter components

All 61 offline Python tests passed. Both breakout instances returned [unknown, unknown, false, true] against the hand fixture.

## P4-09 — Structured sizing and risk

All 62 network-isolated research tests passed. A pinned two-candle experiment using 50% of ten quote units bought five base units at one; applying a two-unit cap bought two. Both results recorded the compiled strategy revision.

## P4-10 — Structured rule editor

In an isolated 1100 × 1200 Sway profile, Strategy Studio loaded the registered components and the P0-12 example. Adding an SMA rule produced `sma1` with period 3 and input `close`. The production compiler accepted the edited draft and returned its SHA-256 revision. A controlled bridge request with a boolean component on the numeric port returned a typed diagnostic.

## P4-11 — Visual node editor

The first native graph check showed an empty canvas and a WebKit ResizeObserver error. Keeping measured dimensions in controlled node state and ignoring unchanged measurements restored the rendered graph. The retest showed ten components and their connections. A Wayland pointer connected the `short` output to the `sma1` input.

## P4-12 — Shared rule and graph definition

Switching back to Rules displayed `short` as the input on `sma1`. Saving the draft, restarting Quanta and inspecting the disposable WebKit profile confirmed that the rewired input persisted. The saved definition compiled to `af18140d700fa9859148c64deda45ba5926a8f8b87f1ba680868869bc3e38563`. A separate network-isolated backtest worker used those saved bytes to replay the pinned 1,440-candle BTCUSDT version. It recorded the same strategy revision, 90 fills and final equity of 1003.3283 in the checksum-verified result `6bfab3a98ccface4ed965f51da1cba9f5d614a520f723b0b03e90ce85196db92`. The worker invocation verified this path independently of the Results form.

The editor saves one local draft. Immutable strategy publishing and revision management are P4-18 onward. Custom Python remains subject to the approved-code boundary.

## Editor checkpoint regression

On 7 December 2026, `./scripts/check-foundation.sh --native` exited 0. It passed 75 contract tests, 16 desktop tests, 62 Python tests and 20 Rust tests, plus the locked build and native workspace restore, job and loopback mentor checks. The opt-in public model discovery case was ignored. Desktop-feature strict Clippy also exited 0. Vite reported the 1,107.59 kB JavaScript chunk size.

## P4-13 — Python component interface

The Studio bridge returned declared version, typed ports, parameter bounds and warm-up without loading source. A Boolean Python output compiled as the graph entry condition. Reordering nodes preserved the revision. Source, dependency and warm-up changes each changed it. The existing built-in example retained its revision. The compiler rejected mismatched ports, unknown references, invalid parameters and versions, reserved IDs and executable fields.

The reference evaluator and experiment entry point rejected the custom plan before reading market data. Batch evaluation rejected it before computing columns.

The locked native Foundation gate passed 177 automated tests, the native Sway smoke check and desktop-feature strict Clippy. Vite reported the existing large-chunk warning.

## P4-14 — Programmatic strategy interface

The Studio bridge exposed parameter bounds, defaults and the revision. Explicit defaults produced the same revision as omitted defaults. Parameter, code identity and lookback changes each changed the revision. The runtime contract returned only the latest declared window and detached it from the underlying candle records. Warm-up and gaps withheld the grant, and future history was rejected. The simulated intent decoder accepted abstention and valid long-only spot intents, and rejected unsupported sides, fields and quantities. The production experiment path rejected execution before market data access pending P4-15.

The locked native Foundation gate passed 182 automated tests, the native Sway smoke check and desktop-feature strict Clippy. The Vite chunk warning persisted.

## P4-15 — Approved-code execution isolation

With `QUANTA_TEST_ISOLATION=1`, the target sandbox withheld a synthetic profile file, denied filesystem writes, socket creation and process creation, and presented an empty environment. Unchanged reviewed bytes bound successfully; a different dependency identity, changed approval bytes, a stale review hash and revocation failed. An infinite loop and oversized reply failed within the worker limits; a subsequent probe passed.

The standard backtest worker used separate approved programmatic and structured fixtures on a pinned three-candle synthetic series. Both withheld decisions during warm-up, emitted a buy and settled one base unit through the standard next-open path. A rerun after revocation produced no additional result. Tests ran against the supported local Arch profile with the real sandbox.

The locked native Foundation gate with isolation tests enabled passed 186 automated tests, the native Sway smoke check and desktop-feature strict Clippy. Vite reported the existing chunk size warning.

## P4-16 — Monaco source editor

A disposable Sway profile opened the Python tab, rendered both lines with syntax highlighting, marked an invalid token at line 2 column 17 and showed source and dependency digests after the edit was corrected. Saving and reopening in a fresh process restored the exact edited source. The final walkthrough recorded zero UI failures. The headless checks also verified that syntax checking compiled without executing top-level code, rejected invalid or oversized source and hashed the exact UTF-8 bytes.

The first native pass overlapped lines because WebKit blocked Monaco's generated style attributes. A later pass exposed an expected cancellation in Monaco's WebKit clipboard handler as a workspace failure. The final pass allowed inline styles through the style directives and handled the exact cancellation without reporting a workspace failure. The worker is bundled locally.

The locked native Foundation gate with isolation tests enabled passed 189 automated tests, the Sway smoke check and desktop-feature strict Clippy. Vite reported a 1,112.07 kB entry chunk and a lazy 3,216.14 kB Monaco chunk.

## P4-17 — External editor support

In a disposable Sway profile, Studio opened the supported Foot and Neovim pair on the Python draft. A save loaded into Monaco. A subsequent save with changes in both editors preserved the Studio buffer and displayed both resolution actions. Keeping Studio retained the local edit. Accepting a later external save loaded the external text, and saving the draft persisted the chosen content. Closing Quanta while Foot and Neovim were open reaped both processes and removed the scratch directory.

Rust checks verified private file creation, atomic UTF-8 replacement, and rejection of symlinks, hard links, directories, invalid UTF-8 and oversized files. The locked native Foundation gate with isolation tests enabled passed 191 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-18 — Strategy drafts and versioning

In a disposable native profile, Studio published the structured example, saved a working draft under a different strategy ID and ran the published snapshot against eight pinned synthetic candles from Results. The result recorded the selected published revision and all eight decisions. Restart restored the independent editable draft.

The store checks preserved invalid drafts across reopen while rejecting invalid publication. Reordering structured nodes reused the same published revision, and semantic edits created a separate revision. Programmatic publication preserved the exact source and code identity. Its published revision failed execution before separate approval, then settled the expected one-base-unit fill after approval in the real sandbox. The locked native Foundation gate with isolation tests enabled passed 196 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-19 — Component versioning

In native Studio, the component picker showed two versions of the same Python component. Adding version 2 applied its parameter default and the compiler accepted the resulting graph. The saved draft contained the exact published version 2 declaration and source identity.

The library tests checked create-only publication, repeat publication, conflict on changed source under the same version, reserved IDs, the required Python entry point and version discovery without source. A graph containing versions 1 and 2 kept the same revision when declarations were reordered. A real sandbox replay used each version's distinct source and settled the expected one-base-unit fill. The locked native Foundation gate with isolation tests enabled passed 199 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-20 — Strategy branching and lineage

A native Studio walkthrough selected the published example, created a branch under a new strategy ID, saved its draft and published the branch. The checksum-verified child pointed to the original revision. The draft retained the parent, the root kept its ID and definition, and Studio displayed the child followed by its parent.

The Python tests covered structured and programmatic branches, source preservation, idempotent continuation, and rejection of missing or cross-kind parents. The locked native Foundation gate with isolation tests enabled passed 202 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-21 — Strategy creation wizard

A native walkthrough opened the optional wizard, rejected a missing ID, reviewed both starter configurations and created structured and Python working drafts. The structured draft compiled, the Python draft passed syntax checking, and save persisted both. The private library contained no published revisions after creation and save.

The desktop tests covered detached structured starter settings, the programmatic candle grant and invalid IDs, periods, quantities and lookback. The locked native Foundation gate with isolation tests enabled passed 205 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-22 — Component metadata and contextual explanations

In a native Strategy Studio session, selecting Close showed its calculation, example and availability limit. Selecting a published Python component showed the author-provided explanation and the declared one-bar input grant. The Python tests covered all built-ins, detached catalog metadata, bounded custom fields and revision changes when a pinned explanation changes.

The locked native Foundation gate with isolation tests enabled passed 207 automated tests and the Sway smoke check. Desktop-feature strict Clippy passed independently. The Vite large-chunk warning persisted.

## P4-23 — Universal inspector foundation

In a disposable native workspace, the same docked Inspector showed the selected Close component, an opened eight-candle dataset and a checksum-verified backtest with one fill. Before opening the dataset it showed the document identity. Returning to Strategy Studio restored the component projection, and switching to Results hid the inactive research selections.

The desktop tests verified active-document scoping and independent selection clearing. The locked native Foundation gate with isolation tests enabled passed 209 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-24 — Interactive signal previews

A native Strategy Studio walkthrough previewed the sample entry condition on eight pinned synthetic candles. The first observation displayed unavailable inputs and output. Clicking the last point moved the cursor and slider to the later available close and displayed the exact false output, false left input and true right input.

The Python checks exercised true, false and unavailable values, late-close handling, gap resets and state carried into subsequent pages. The preview shares the structured node evaluator with replay and limits the preview to the first 2,048 one-minute source candles of built-in graphs. The locked native Foundation gate with isolation tests enabled passed 212 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-25 — Accepted and rejected signal inspection

A native Results walkthrough reopened a verified four-candle fixture containing one rejected buy, two fills and a cancelled final order. Selecting the rejected buy showed its candle, simulated order ID, decision time and balance-or-size rejection in the Inspector. Selecting the later filled buy updated the same Inspector. The rejection filter returned only the rejected decision.

Python tests confirmed the outcomes and decision-to-order joins from the immutable result, and validated filtered paging. The locked native Foundation gate with isolation tests enabled passed 214 automated tests, the Sway smoke check and desktop-feature strict Clippy on rerun. The first smoke run had stayed in Research after the automated workspace switch. The Vite large-chunk warning persisted.

## P4-26 — Strategy verification tools

In native Studio, preflight reported the structured example's compiler revision, nine validated nodes and a seven-bar minimum for both conditions. The Python starter reported its one-bar lookback and that source approval was required.

The Python checks covered an unused graph node, invalid root references, callback signature validation, and approval before and after revocation. A real sandbox probe confirmed runtime setup without executing a fixture whose authored top-level code would raise. The locked native Foundation gate with isolation tests enabled passed 218 automated tests, the Sway smoke check and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## P4-27 — Strategy templates and cloning

A native Studio walkthrough selected the Bollinger Bands reversion template, cloned it into an editable strategy, compiled and published the clone, and opened the same definition in Rules and Graph. The stored snapshot retained the template ID and version.

The five starter graphs compiled with minimum contiguous warm-ups of 7, 15, 20, 21 and 35 bars for SMA crossover, RSI reversion, Bollinger reversion, Donchian breakout and MACD momentum respectively. A 40-candle flat fixture produced no entry or exit after warm-up. Independent checks verified integer Bollinger bands for [3, 7] and the Donchian comparison against the previous completed high.

The locked native Foundation gate with isolation tests enabled passed 222 automated tests, native Sway smoke and desktop-feature strict Clippy. The Vite large-chunk warning persisted.

## Phase 4 exit gate

Strategy Studio passed the exit gate on 7 December 2026. The native checks verified shared Rules and Graph editing and restart, immutable publication and branching, template cloning, signal previews and outcome inspection. A pinned five-candle fixture cloned a Donchian template, used an independently versioned and explicitly approved Python component, published the strategy and replayed that immutable revision twice. Both worker runs produced the same saved artifact ID and the expected next-open fill at 4.

The Python execution evidence covers the verified Arch x86-64 CPython 3.14.10 standard-library profile. Interactive signal previews cover built-in graphs over a bounded historical prefix. Analytics Studio begins at P5-01.
