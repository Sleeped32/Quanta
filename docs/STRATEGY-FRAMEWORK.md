# Quanta strategy framework

## Definitions and execution

A canonical structured strategy stores a stable strategy ID, schema version, immutable revision ID when published, parents, parameters, typed component nodes and edges, entry/exit actions, sizing, risk rules and declared data requirements. Keep graph positions and editor preferences as presentation metadata. Rules and the graph editor change one definition. Invalid intermediate drafts can be saved or recovered with problems visible, while run-ready definitions pass the same shared validation.

Validate parameter types, ranges, defaults and constraints, input and output port types, missing dependencies, unsupported cycles, timeframe availability and warm-up. Attach diagnostics to the owning nodes, fields or connections. Ordinary component edges should be acyclic. Any supported state or temporal behaviour is explicit in a component contract. Distinguish missing data, null values and warm-up from an evaluated false condition. Build an execution plan only from a valid definition.

Programmatic Python strategies can expose parameters, data needs, and a documented runtime entry point. Python components can be used in structured strategies when they declare a compatible contract. Full Python source remains a source document with its own version and checksum. Graph and rule round-tripping covers features both structured editors represent.

## Component catalogue

| Category | Initial and planned examples |
|---|---|
| Indicators | SMA, EMA and RSI in validation, plus MACD, ATR, Bollinger Bands, ADX and VWAP as coverage grows |
| Signals and conditions | Crossovers, thresholds, breakout, divergence, comparisons, logical groups and temporal conditions |
| Filters and regimes | Volume, liquidity, volatility, trend, range and session |
| Risk and allocation | Fixed quantity, equity allocation, volatility-adjusted sizing, exposure, stop, target and trailing exit |
| Execution and portfolio | Market, limit and conditional intents, allocations and rebalancing |
| Composites and custom | Reusable typed subgraphs and approved Python extensions |

Every component declares ID/version, parameter schema, input/output types, warm-up, data dependencies, compatibility and validation. Maintain a plain-language explanation, formula or behaviour, example and applicable limitations. Shared metadata powers the inspector, help, graph, structured editor, playground and previews. Share implementation or verify equivalent output across runtime paths.

The production catalog returns a title, summary, calculation, example and limitations for each built-in component. A Python declaration may add a `metadata` object containing `title`, `summary`, `behavior`, `example` and `limitations`. These bounded plain-text fields are pinned with the version. Studio uses the declared data window and output type alongside the explanation.

## P4-13 Python component declarations

A schema 1 structured definition may add a `python_components` array. Each declaration pins one ID and positive version, up to eight named `number` or `boolean` inputs, one scalar output, up to eight integer parameters with inclusive `min`, `max` and `default`, a `warmup_bars` count from 1 to 512, and the lowercase SHA-256 digests `source_sha256` and `dependencies_sha256`. Parameter values and bounds use the JSON safe-integer range. Component IDs cannot shadow built-ins. Input and parameter names must be distinct and cannot use `id`, `op` or `version`.

A custom node uses the existing flat node shape. For a declaration named `above-floor` with a numeric `price` port and integer `floor` parameter, use `{"id":"custom","op":"above-floor","version":2,"price":"close","floor":30}`. The node carries explicit parameter values. Numeric graph values use integer atoms and `null` represents an unavailable output. Boolean outputs can feed conditions and entry or exit roots. The one-minute graph supplies declared inputs from completed observations. The Python entry point is `evaluate(inputs, parameters)`. Each named input carries its oldest-first contiguous window of `warmup_bars` known values. The worker returns a scalar of the declared type or `None` for an unavailable value. The runner will withhold calls during a gap or while the required input window is incomplete.

The production compiler validates and hashes the declarations with the graph, including both code identities. The Studio bridge accepts the declarations with its catalog request and returns editor metadata. Compilation treats those identities as metadata. Custom plans require approval and isolated execution in the reference path. Batch mode supports built-ins.

## P4-14 Programmatic Python strategies

Use the `programmatic` experiment strategy with a schema 1 definition containing `id`, `timeframe` (`1m`), `lookback_bars` (1–512), `source_sha256`, `dependencies_sha256` and a `parameters` dictionary. The dictionary uses the same bounded integer declarations as Python components. An optional `values` dictionary overrides named defaults. The compiler hashes the complete declaration with resolved values, so an omitted default and an explicit matching value produce the same revision. The Studio bridge's `validate_programmatic` operation exposes the revision, parameter schemas and resolved values.

The entry point is `on_close(context)`. The context has oldest-first `candles`, current `portfolio` and resolved `parameters`. Candles contain OHLCV as decimal strings and millisecond open, close and availability timestamps. Portfolio `cash` and `quantity` are decimal strings. The grant contains the declared number of contiguous, completed and already-available candles. The callable returns `None` or a dictionary with `side` (`buy` or `sell`) and optional positive `quantity_atoms`. Omitted quantity uses the existing simulator policy. Settlement stays on the standard long-only simulated next-open path.

## Run approved source

On the supported Linux profile, the owner can register reviewed source for the local research worker. Use the source digest you verified during review. The command returns both identities for the corresponding declaration.

```sh
market_root="${XDG_DATA_HOME:-$HOME/.local/share}/org.quanta.desktop/private/market"
research/.venv/bin/python -I -B -m quanta_research.isolated_python "$market_root" approve strategy.py --sha256 "$reviewed_digest"
research/.venv/bin/python -I -B -m quanta_research.isolated_python "$market_root" revoke "$reviewed_digest"
```

The backtest worker resolves approvals for custom structured and programmatic definitions. Both paths use the existing simulated settlement engine. [Isolation and dependency profile](SECURITY.md#p4-15-approved-python-on-arch-linux)

## Strategy revisions and trust

Drafts are editable. Publishing creates an immutable version and captures exact component versions, code hashes and dependency metadata. Cloning and branching retain lineage. Experiment inputs link to the revision and resolved parameters. A required component that is missing or revoked causes a clear reproducibility error. Migrations preserve existing revisions and publish a new representation when semantics change.

Use the same candidate logic in replay, preview, event-driven and fast modes within each mode's declared capabilities. Replaying or comparing a strategy keeps the original revision reachable. Show component inputs, outputs, signals, accepted/rejected decisions and warm-up reason in the inspector.

Executing user code requires the approved-code policy in [security](SECURITY.md). Hash the content and dependencies being approved, use a restricted worker with explicit data grants, and invalidate approval when the relevant content changes. Code generated by a provider enters the same review path as imported code.

### P4-18 Strategy drafts and published revisions

Strategy Studio stores the current editable draft for each editor kind in the private research library. Draft saves accept intermediate syntax or graph errors. An existing WebKit draft is offered when the private library has no draft for that editor. Saving moves the working copy into the library. Programmatic drafts include source and the editable JSON manifest. Publishing compiles the graph or validates the source and programmatic contract, then writes a checksum-addressed immutable snapshot. Python source identities come from the saved bytes.

Load any published revision into the editor to continue from its contents. Results can select a published strategy revision directly. The worker reopens and verifies that snapshot, and the result records both the snapshot ID and the compiler revision. Python execution still requires separate source approval.

### P4-19 Published component versions

A Python component version lives under one immutable component ID and version. Publication validates its declaration and the source's top-level `evaluate` entry point, then pins the source and dependency identities. Repeating the same publication reuses the existing version. Changed bytes or metadata require a new version. Structured graphs save exact component declarations and may use more than one version of a component. Replay opens the approval for each resolved source identity.

### P4-20 Strategy branching and lineage

Load a published revision to continue that strategy or branch from it with a new strategy ID. The working copy keeps its parent through draft saves. Publication verifies the parent's checksum and strategy type, then includes that parent ID in the new immutable revision. Republishing the parent's identical contents reuses its existing revision. Existing root revisions retain their original IDs. Studio shows the selected revision and its ancestors newest first, with pagination for longer histories.

### P4-24 Signal preview scope

The interactive preview uses the same forward evaluator as structured replay. It reads a verified one-minute dataset and samples a prefix of up to 2,048 source candles. Each requested page retains state from preceding observations. The preview shows late observations and unavailable inputs separately from false conditions. It supports built-in graphs. Approved Python strategies run in the backtest worker.

### Component behaviour traces

In Strategy Studio, select a built-in component and expand **Signal preview**. The output and each input port have separate tracks aligned by observation. Click any track or move the keyboard-accessible observation slider to inspect every value at the same candle. Boolean tracks step between false and true. A missed candle or unavailable point breaks the line. The output track marks late observations separately from warm-up and missing inputs.

### P4-26 Strategy preflight

Preflight verifies the draft with the production compiler and reports the earliest possible outputs on contiguous, known data. It identifies nodes outside the decision paths. The Python preflight validates the manifest and callback declaration, checks source and dependency approval, and probes the isolated runtime after approval. Source code is never executed during preflight.

## Initial strategy templates

Studio provides moving-average crossover, RSI mean reversion, Bollinger Bands reversion, Donchian breakout and MACD momentum. Each template targets one-minute spot candles and shows the minimum contiguous warm-up from the internal compiler. Use **Templates → Clone template** to open an editable copy. The published revision retains the original template ID and version.

The Bollinger components use two population standard deviations with integer rounding. The Donchian template compares the current close with the preceding completed candles' highs and lows. These are research starters for simulated replay. [Template fixtures](validation/PHASE-4.md#p4-27--strategy-templates-and-cloning)

## P0-12 strategy contract and batch boundary

The Phase 0 JSON contract uses schema version 1, a stable strategy ID, one-minute UTC candles, an integer fixed buy quantity in base atoms, and named entry and exit conditions. Node IDs are unique. Each node declares a supported component version and exact fields, and names its inputs through typed references. The compiler rejects missing dependencies, cycles, incompatible port types and unsupported fields or timeframes before running. It canonicalizes node order for the strategy revision SHA-256, so rearranging node declarations leaves the revision unchanged. The headless contract is usable independently of the prototype graph editor. [Example definition](../tests/reference/spot-strategy-v1.json)

| Component | Phase 0 semantics |
|---|---|
| Close and constant | Numeric inputs use integer values at the declared eight-decimal scale. The close enters the strategy only when the source candle is complete. |
| SMA and EMA | SMA is the floor of the rolling mean over the declared period. EMA seeds with that mean and updates by flooring `(2 × current + (period − 1) × prior EMA) / (period + 1)`. |
| RSI | Seed the Wilder gain/loss averages from the first period of price changes, then update with Wilder smoothing. Floor the averages and output in integer units. The scale is 0–100 at eight decimals. A flat series produces 50 and a series with gains and no losses produces 100. |
| Conditions | Comparisons and conjunction propagate an unavailable input as unavailable. Crossovers require valid prior and current values. Prior equality permits a cross when the current comparison becomes strict. An unavailable condition does not submit an order. |
| Fixed allocation | A true entry condition buys the specified base quantity when flat. A true exit condition sells all inventory when long. Order acceptance, execution, fees and insufficient-cash outcomes use the P0-11 policy. |
| Python extension fixture | The built-in `python_offset` v1 takes one numeric input and an integer offset, propagates unavailable values, and returns a numeric output. Its source hash contributes to the strategy revision. The runner accepts this fixed trusted implementation on the reference path. Loading arbitrary Python and approving user code remain future work. |

The reference path computes components as completed candles are revealed. Batch mode builds price-only columns with forward recurrences, then walks the validated timeline in order. Each step settles the pending order before making the next decision. Both paths use the same component arithmetic and P0-11 settlement and portfolio operations. Independent indicator expectations and complete trace comparisons verify the result at zero tolerance in integer units. [Reference trade policy](RESEARCH-ENGINE.md#p0-11-reference-spot-policy)

Batch mode accepts at most 100,000 contiguous, unique BTC/USDT minute candles and the built-in numeric and Boolean components. It rejects Python nodes before loading market data in the CLI, and rejects gaps and duplicate candles during preparation. Use the reference path for the trusted extension fixture or for gaps and exact repeats. Other timeframes, advanced orders, custom state, dynamic sizing, and arbitrary Python remain outside this validated contract.

Use the existing JSON runner with a scenario containing `config` and exactly one of `candles` or `dataset_id`. With `--strategy`, orders come from the strategy JSON. Select `--engine reference` or `--engine fast`. Both modes report the strategy revision, source hashes, condition states, and reference-shaped orders, fills and marks. The original scheduled-order CLI remains available.

```sh
lab="$PWD/prototypes/quanta-lab"
export PYTHONPATH="$lab/python" PYTHONDONTWRITEBYTECODE=1
"$lab/python/.venv/bin/python" -m unittest discover -s tests/reference
"$lab/python/.venv/bin/python" tests/reference/verify_strategy_parity.py
```

Add `--store` and `--dataset-id` to include the pinned P0-10 dataset in the parity run. [Raw comparisons and performance figures](validation/RESULTS.md#p0-12--strategy-contract-and-fast-engine-feasibility)
