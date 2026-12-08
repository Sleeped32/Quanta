# Quanta research engine

## Data contract

Normalised candles identify provider, venue, instrument, timeframe, UTC open/close, OHLCV, completeness and source snapshot. Instrument metadata declares quote/base currencies, tick and quantity rules and later contract details. Order observations deterministically. Reject invalid values and conflicting duplicates or retain them as explicitly quarantined inputs. Store quality facts including gaps, missing observations, duplicates, provenance, coverage and acquisition parameters. Resampling declares UTC bucket alignment and completeness rules. It preserves source gaps and excludes incomplete bars from the completed history.

Maintain immutable dataset versions and fingerprints over a defined canonical representation. Record raw source metadata and adapter/schema versions. An incremental update publishes a new manifest and preserves older experiment references. A reproducible synthetic dataset also records its generator/version, seed and scenario parameters.

### Production v1 market data contract

The spot instrument record identifies a venue and instrument, distinct base and quote assets, and positive price and quantity increments. A candle repeats the instrument ID and venue, identifies the provider and source snapshot, and records OHLCV in canonical decimal strings of up to 64 characters. Volume is in base units. Runtime validators compare prices exactly without floating-point conversion.

Open and exclusive close are UTC epoch milliseconds within the safe JSON integer range, and their difference is the positive timeframe. A completed candle has an availability time at or after close. An incomplete candle has null availability. Use both instrument ID and venue to match a parsed candle to the associated metadata.

Use `@quanta/contracts/market-data` in TypeScript, `quanta_desktop_host::market_data` in Rust and `quanta_research.market_data` in Python. Each parser validates decoded JSON. The accompanying context validator checks the parsed identity. [JSON Schema](../packages/contracts/schemas/market-data-v1.schema.json) · [Shared fixtures](../packages/contracts/fixtures/market-data-v1.json) · [Verification](validation/PHASE-2.md#p2-01--instrument-and-market-data-contract)

### Historical provider interface

Adapters in the research process implement `HistoricalProvider` by declaring their provider ID, supported timeframes and maximum candles per read, resolving v1 instrument metadata, and yielding candidate v1 candles. Consumers call `read_history(provider, request)`. A request identifies its venue and instrument, timeframe, UTC range and availability cutoff in milliseconds. Its span may cover at most the advertised number of timeframes.

The start is inclusive. A candle closing exactly at the exclusive end qualifies. Completed candles must be fully contained and available by the cutoff. A successful result contains detached metadata and a tuple of candles in adapter order, including an empty tuple for a valid read with no observations. Invalid requests or responses raise `ValueError`. Adapter exceptions propagate and a failed read returns no partial batch. P2-07 owns sequence checks such as gaps and duplicates. [Python interface](../research/src/quanta_research/market_provider.py)

## Simulation loop

For each event, advance the chronological clock, reveal eligible observations, process eligible fills, update the ledger, evaluate strategy/risk where scheduled, and record valuation and traces. Specify the exact precedence for same-time event types and a stable secondary order for instruments, strategies and order IDs. Each component reads a bounded history as of the simulation clock, including the close availability of higher-timeframe bars. Warm-up affects signal eligibility and is recorded in the manifest.

Use the event-driven engine as the verification reference. P0 and the initial P3 path start from spot, long-only and market orders. A proposed baseline for close-driven evaluation is a signal on the completed bar followed by a market fill at the next eligible bar open, with configured slippage, fees and precision. Treat the final interval, gaps, locked balances and missing quotes explicitly. Proposed default end-of-data policy leaves open positions marked to market and reports them separately. Any forced close must be configured and documented.

Order states represent submission, acceptance/rejection, fills and terminal outcomes. Introduce amendments, partial fills, limit and stop orders only with defined eligibility and deterministic ordering. For OHLC bars with an ambiguous stop and target, report ambiguity and use only the configured, supported policy. Examples include conservative precedence or rejecting the run for an ambiguous interval. Document whether mark, bid/ask or last price is used. Additional models for liquidity, latency, funding, margin and liquidation declare data requirements and fail clearly when those requirements are unmet.

## Accounting and analytics

Represent balances, reservations, quantities, costs and marks with declared precision and rounding. Book each fill once. Apply rounding and fee currency consistently and expose realised/unrealised P&L, net equity, orders, positions, trade and cost attribution. In the simple single-quote spot case, equity reconciles to quote cash plus marked base inventory. Cash and available holdings must respect the declared account constraints. Portfolio simulations route simultaneous orders through a joint ledger where capital is shared. Independent batch results retain their separate starting balances.

Results use a versioned common contract across compatible engines. Expose period, clock, units, baselines, valuation, input identities and defined tolerances. Register metric definitions with key/name, formula, units, sampling and annualisation rules, benchmark conventions and reasons for undefined results. Keep cost/decision traces linked by IDs. Publish provenance alongside aggregate charts and exports.

### P5-01 Metric calculation registry

Registry version 1 defines final equity, fill count, execution fees, net return and maximum drawdown. Each entry exposes its stable key, formula, units, sampling, annualisation, baseline and applicable undefined condition. Quote amounts are exact decimal strings and relative metrics are reduced integer ratios. New results record the registry version. Results created before the registry retain their saved values and can display matching definitions for the original metrics.

### P5-02 Return and profitability

Registry version 2 adds exact net, realized and unrealized P&L. Net P&L is final equity less starting equity. Realized P&L deducts allocated cost basis from net sale proceeds. Unrealized P&L marks the remaining inventory at the final available close and deducts its remaining basis. The replay's quote asset accompanies these monetary values. Relative return still uses starting equity as the denominator. Earlier saved results retain their original metric sets.

### P5-03 Risk-adjusted performance

Registry version 3 adds annualised volatility, Sharpe, Sortino and the eligible return count. Returns are simple equity ratios over one pinned timeframe. Both the source candle and availability timestamps must be contiguous. Skip duplicate source marks, intervals across gaps and returns from a zero equity baseline.

Annualisation scales by the square root of the number of pinned bar intervals in 365 days. Volatility uses sample standard deviation. Sharpe uses a zero risk-free return. Sortino uses a zero target and the root mean square of negative returns across all eligible bars. At least two returns are required. A zero denominator leaves the corresponding ratio undefined. The result stores decimal values rounded half-even to twelve fractional places.

### P5-04 Drawdown episodes

Registry version 4 adds the longest observed drawdown duration. An episode starts at the last equity peak before a decline and recovers at the first known mark at or above that peak. The trough is the earliest lowest mark within the episode. An episode still open at the final mark records its observed duration and uses an empty recovery time. Depth uses exact equity ratios. The result separately identifies the deepest and longest episodes.

### P5-05 Return distributions

Registry version 5 adds the 25th, 50th and 75th percentiles over the same eligible bar returns as risk analysis. Use linear interpolation at `(n − 1) × percentile` on the sorted sample. Persist sign counts, range and up to twelve equal-width intervals. Intervals include their lower bound, and the last interval also includes the upper bound. A constant sample uses one interval. An empty sample leaves the percentiles unavailable.

### P5-06 Trade expectancy and statistics

Registry version 6 groups fills from the first buy until inventory returns to zero. A cycle may contain several buys and partial sales. Its net P&L is the sum of the sale realizations after fees. Win rate includes flat trades in its denominator. Expectancy includes all closed trades, and profit factor divides winning P&L by the magnitude of losing P&L. A position that remains open is excluded from completed-trade metrics. Mean quote amounts use half-even rounding to twelve fractional places.

### P5-07 Holding-period analysis

Registry version 7 stores elapsed milliseconds for every completed position cycle, including time across gaps in candle coverage. Its mean and median use exact integer ratios. Shortest and longest durations use integer milliseconds. Open position age is measured separately from the first entry fill through the last available equity mark and is unavailable if no mark exists at or after that entry.

### P5-08 Trade excursions

Registry version 8 measures marked equity against cash immediately before entry. This includes settled fees, slippage, and partial realizations within the same position cycle. It samples post-fill equity at the observed open and uses fresh closes after entry in availability order. The zero starting excursion bounds the favourable value from below and the signed adverse value from above. Recorded extrema carry observation timestamps and settled order IDs. Candle highs and lows supply no inferred intrabar execution or marks. The run-level extrema use completed trades, and Results lists open-position values separately.

### P5-09 Winning and losing streaks

Registry version 9 counts consecutive positive and negative net P&L outcomes in settlement order. A flat outcome ends the current sequence. The longest streak of each kind uses the earliest tied sequence and stores the first and last exit order IDs. Results also shows the winning or losing streak ending at the latest closed trade, when present. Open positions contribute only after closure.

### P5-10 Execution cost attribution

Registry version 10 adds buy and sell fees, buy and sell slippage, total slippage and total execution cost. Slippage is the adverse difference in rounded gross between a settled fill and its same-quantity reference open. It includes execution tick and quote rounding under the pinned policy. Costs sum all settled fills, including entries that stay open. Result fill records retain order IDs, fees, slippage, and reference and settled prices. The aggregate measures observed fill costs and does not model a different replay.

### P5-11 Exposure analysis

Registry version 11 reports invested milliseconds and their fraction of the first replay event through the final equity mark. It uses the union of completed position cycles and the observed age of any open position. Elapsed time spans gaps in candle coverage. Gross long exposure is marked inventory value divided by positive total equity. Mean and peak gross exposure sample fresh available closes and include eligible flat-inventory marks as zero. The mean rounds half-even to twelve fractional places and the peak is saved as an integer ratio.

### P5-12 Market regime classification

The replay pins regime policy version 1 and writes labels with source and availability timestamps for each fresh market close. Twenty returns are required at the pinned timeframe, with matching source and availability intervals. A gap restarts warm-up and an older late close leaves the current regime unchanged. Trend is up at a trailing cumulative simple return of at least 100 basis points and down at at most −100 basis points. Values in between are range. Volatility is high when mean absolute one-bar return reaches 100 basis points and low below that threshold. These are fixed per-timeframe thresholds. The policy and per-dimension counts accompany the saved classification trace.

### P5-13 Regime performance

Performance schema version 1 groups by trend and volatility known at the interval's starting mark or the trade's first fill. The shared risk sampling rule selects contiguous positive-baseline bar returns. The table reports observations, arithmetic mean return and summed marked P&L over those bars. Closed trades use net P&L and are counted independently of the returns. An unclassified group includes outcomes whose starting regime was unknown, including during warm-up. The two P&L columns describe overlapping views of the same run.

### P5-14 Profit concentration

Registry version 12 measures the share of positive closed-trade P&L from the largest winner, up to five leading winners and the top tenth of winners. The tenth uses the ceiling of the winning-trade count divided by ten. Tied profits retain settlement order. Ratios preserve exact integer pairs and are undefined with no profitable closes. The contribution list retains up to five exit order IDs, close timestamps and net quote P&L.

### P5-15 Signal and rejection diagnostics

Results derives diagnostics from the checksum-verified decision and order ledgers. Every decision contributes one action and one outcome. Rejection and cancellation reasons come from actual order settlement. No-order reasons come from the decision. The twelve most frequent reasons per outcome are shown in count order with code order breaking ties. Selecting a reason filters that outcome in the paginated signal journal, retaining the original decision and linked order IDs. Verified older results use the same projection.

### P5-16 Benchmark comparison

Registry version 13 compares the strategy with an independent account using the same starting cash, instrument, dataset, closing marks, fees and slippage. Buy and hold submits one all-in buy after the first available close and fills at the next eligible open under the same settlement policy. A rejected or cancelled entry leaves the benchmark in cash for the remainder of the replay. Both accounts use marked equity at the final available close and the benchmark carries no strategy exits. Excess P&L is the difference in final equity. Excess return is the difference of the two net returns, displayed in percentage points.

### P5-17 Interactive trade inspector

Results pages completed trades in settlement order and fetches the selected trade's linked fills in separate pages of up to 24 records. The checksum-verified reader preserves the trade's original fill order IDs and checks that the referenced fills agree with the saved ledger. The Docked Inspector shows duration, net P&L, endpoint order IDs and excursions when present. Older results with saved closed-trade records remain inspectable, with duration derived from entry and exit when absent.

### P5-18 Analytical charts

Results renders marked equity and peak-relative drawdown on the same time axis. The verified projection calculates drawdown over the full available mark sequence before sampling. Equal availability timestamps use their last valuation for display. Large runs preserve endpoints, each bucket's low and high equity, and its deepest drawdown in a maximum of 194 display marks. The chart identifies its display and source counts. Exact saved metrics continue to use the full sequence.

### P5-19 Virtualised trade tables

The closed-trade list uses overlapping windows of up to 24 records and models the full scroll range with spacer rows. Row numbers and selections retain their original position in the verified result. A short scroll debounce avoids repeated reads while moving through the list. Returning from a trade's linked fills restores the previous list position.

### P5-20 Multi-experiment comparison

Compare up to four saved results by adding the open result or pasting a saved result ID. Each column retains its original dataset, strategy revision, starting cash, costs, quote asset and metric registry. Differences in those comparison conditions are displayed alongside the loaded results. Older artifacts retain their original metrics and missing values remain unavailable. Opening a compared result uses its full saved ID.

### P5-21 Deterministic research observations

Observation rule version 1 reports actual rejected orders, a final unrecovered drawdown episode, a largest trade providing at least half of positive P&L across at least two winning trades, and a strategy return below the filled buy-and-hold benchmark. Rules read the verified saved artifact and its decision diagnostics locally. Each observation links to its underlying evidence in Results. Missing evidence suppresses the applicable rule.

### P5-22 Metric definitions and contextual help

Results displays the calculation definition for each registered metric present in the saved artifact. It reports the registry version, formula, sampling, baseline, annualization, unit and defined reasons for an undefined value. Contextual controls select net return and maximum drawdown directly. The reader returns available definitions for legacy metrics and shows an explicit unavailable state for unsupported registry versions.

### P5-23 Historical chart links

Trade entries and exits link to the candle where the first and last fills settled. The deepest drawdown links to the source candle of the recorded trough valuation, retaining its separate availability timestamp. The price chart reads a bounded candle page centred on the exact pinned dataset row where possible. A missing evidence candle fails explicitly.

### P5-24 Research report exports

The local export publishes a versioned `report.json` and `metrics.csv` from the checksum-verified saved result. The manifest records the result, dataset and engine identities, quote asset, selected run settings, metric definitions and a checksum of the CSV. Numeric ratios use separate numerator and denominator columns. The source label appears when the pinned dataset is available. Code, credentials and raw dataset bytes are outside this report format. Files publish together in a content-addressed directory and matching repeats reuse that directory.

## P0-11 reference spot policy

The Quanta Lab reference engine replays one BTC/USDT spot instrument on completed one-minute UTC candles. Starting inventory is zero. Prices, base quantities, and quote amounts use integers with eight decimal places. Fees and adverse slippage use independently configurable whole basis points. The JSON runner accepts data and one scheduled intent per candle. The Python API supplies a trusted test strategy with immutable closed candles, the current position and available quote cash.

### Clock and orders

For each candle, consume its open and resolve the preceding pending order before exposing its close to the strategy. A completed candle becomes available exactly one minute after its open. At the same UTC timestamp, the preceding close and its new signal run before the next open. The open of the signal candle has already passed. A market order fills at the next open only if it is the expected UTC minute, and executes in full or is rejected. A missing open cancels the order at detection. A gap emits no synthetic candles or valuations. Warm-up counts observed closes, and the history window contains at most the configured number of observations.

Exact repeated candles are counted and skipped. Conflicting duplicate opens, out-of-order rows, invalid OHLCV or invalid availability reject the replay. Higher-timeframe data is outside the strategy view. The one pending order is resolved before another can be submitted, so balances cannot be committed twice. The final close marks any open inventory, and a remaining order is cancelled as end of data. Stops, targets and other non-market orders are rejected upon submission, including same-candle stop/target ambiguity.

### Fill and accounting rules

| Item | Rule |
|---|---|
| Quantity | An explicit quantity uses base atoms. An omitted buy quantity uses the maximum affordable amount including fees. An omitted sell quantity uses all available inventory. |
| Execution price | Apply adverse slippage to the next open. Round a buy up to the next price tick and a sell down. Execution uses that modeled price even if it falls outside the observed range. |
| Quote amount and fees | Round buy gross up and sell gross down to a quote atom. Charge the configured fee on gross, rounded up to a quote atom on each fill. Reject sales whose rounded gross is zero. |
| Cash and cost basis | A buy debits gross plus quote fee and adds that amount to inventory basis. A sell credits gross less quote fee and removes its weighted-average share of basis, rounded down. The remaining basis stays with the remaining assets and is fully released on the final sale. |
| Valuation and returns | Mark inventory at the observed close, rounded down in quote atoms. Equity is quote cash plus marked inventory. Realized P&L is cumulative net sale proceeds less allocated basis. Unrealized P&L is marked inventory less remaining basis. Net return is an exact numerator and denominator, or carries an unavailable reason for no marks or zero starting cash. |

Every result includes the policy version, configuration, and SHA-256 of the normalized input sequence. The runner records the engine source SHA-256, the canonical scenario SHA-256, and the pinned catalog dataset ID when applicable. The trace includes close decisions with linked order IDs, fill prices and costs, and every recorded close valuation.

Run the independent fixture and test suite from the repository root.

```sh
lab="$PWD/prototypes/quanta-lab"
"$lab/python/.venv/bin/python" "$lab/python/run_reference_spot.py" tests/reference/spot-rising-run.json
PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$lab/python" "$lab/python/.venv/bin/python" \
  -m unittest discover -s tests/reference -p 'test_reference_spot.py'
```

The example candle arrays contain open UTC milliseconds, availability UTC milliseconds, open, high, low, close and base volume. Prices and volumes are integer ticks and atoms. For a catalog replay, replace `candles` with a full `dataset_id` string, schedule against that dataset’s UTC opens and pass `--store` with the local market store path. Catalog mode uses the pinned storage dependencies and verified P0-10 BTC/USDT data. See the [validation report and results](validation/RESULTS.md#p0-11--reference-engine).

## Fast mode and experiment lifecycle

A fast engine uses the same compatible typed strategies, component semantics and accounting contract. Determine eligibility before execution. Explicitly reject unsupported custom code, stateful behavior, order types or execution assumptions unless parity is verified. Compare decisions, fill price/quantity/timing, ledger and reported equity against event-driven fixtures under identical configuration and documented tolerances. Benchmark only after equivalence.

### P6-01 Production fast research engine

Select fast contiguous replay in Results or pass `engine: "fast"` in the worker configuration. It accepts up to 100,000 verified contiguous complete candles available at their scheduled closes. Close mean uses a constant-time rolling sum with the reference indicator’s decimal precision. Buy and hold and built-in structured graphs retain their reference signal semantics. The path uses the production account settlement, exit policies and result analytics. Custom Python, delayed closes and gaps require the event-driven reference. The selected engine is part of the saved result and report provenance.

### P6-02 Engine compatibility detection

Results can check a proposed fast replay independently or immediately before launching it. Preflight resolves the pinned strategy revision and verified dataset, reads the same eligibility rules as the worker, and returns a reason for gaps, delayed availability, row limits, Python execution or incompatible structured candle precision and timeframe. A user can switch to the reference engine for inputs it supports. The preflight performs no simulated trades or strategy execution.

### P6-03 Cross-engine equivalence

The production regression gate compares full fast and event-driven results for eligible pinned fixtures, preserving exact order outcomes, fills, marks, metrics and analytical traces. Only engine selection in the configuration and engine identity in the result differ. The worker checks also verify distinct result IDs and repeatable fast artifact bytes. A changed future suffix exercises chronological decision and settlement independence.

### P6-10 Parameter constraints and search spaces

The version 1 search contract accepts period, fee basis points, slippage basis points, stop basis points and target basis points. Each parameter declares a set of integer values or an ascending inclusive range and step. Constraints apply exact comparisons between declared parameters or an integer constant. Results previews total and eligible combination counts up to 100,000 and shows a canonical search-space identity. Candidate enumeration uses sorted parameter names and values.

### P6-11 Exhaustive grid search

The grid planner enumerates every eligible candidate in the canonical search order and applies only the candidate’s declared overrides to the current backtest. Period sweeps apply to the built-in close-mean strategy. One grid can contain up to sixteen eligible candidates and must fit the available queue capacity. Admission is atomic. Each trial keeps its exact parameter values, verified result ID and common search-space identity.

### P6-12 Seeded random search

Random search samples one to sixteen eligible candidates without replacement from a validated search space. A 32-bit unsigned seed determines sampling in canonical candidate order using the pinned Python runtime. The planner submits the sample in canonical order, under the same atomic capacity limit as a grid. Catalog version 9 stores the search declaration and seed with the batch. The saved trial configurations record the exact selected values.

### P6-13 Optuna intelligent search

Results can run one to sixteen trials that maximize net return on the selected pinned dataset. Optuna 5.1.0 uses seeded Tree-structured Parzen Estimation after two completed startup observations. The study evaluates one candidate at a time. Candidate proposals must satisfy the declared constraints and differ from earlier candidates. After twelve rejected proposals, seeded reservoir sampling selects an unused eligible candidate.

Catalog version 10 records the sampler version, direction, objective, trial count, seed and exact parameter overrides. Each completed replay contributes the net-return ratio converted to the sampler’s floating-point representation. The result ID still links to the immutable artifact with the exact ratio. Study feedback uses defined objectives from completed original trials. An explicit retry preserves the candidate and its lineage. The observations use the selected dataset and may reflect overfitting to it.

### P6-14 Multi-objective optimisation

For trading research on one pinned dataset, Results can use a joint Optuna study that maximizes net return and minimizes maximum drawdown. The study receives the two metrics individually with their original signs. Both observations must be defined before Optuna can use the trial as feedback. Results displays the two observations with their trial parameters and original result link. Catalog version 11 adds the drawdown observation, and the search declaration saves the two directions. Legacy single-objective studies retain their saved returns and still maximize net return.

### P6-15 Pareto analysis

Open **Pareto frontier** in Results and analyze a study by its ID. A candidate is dominated when another completed trial earns at least as much net return with at most as much drawdown and improves at least one objective. Tied candidates stay on the same frontier. The table shows every original trial, including waiting and incomplete trials, and links to available replays. Frontier membership uses the values supplied to Optuna on the pinned dataset. The saved result carries the exact metrics.

### P6-16 Robustness-first objectives

The **Maximize worst-third return** mode divides one replay’s equity marks into three consecutive windows. With (n) marks, the windows end at observation numbers `floor(n/3)`, `floor(2n/3)` and `n`, counted from one. The first window starts with initial cash. Each later window starts from the preceding window’s closing equity. The score is the lowest of the three fractional returns. Unevenly spaced marks can produce windows of different durations.

Optuna uses the score when the replay has at least three marks, at least one settled fill and positive starting equity for every window. Results displays the observed score with the original net return and saved replay. The objective measures performance across parts of the same pinned historical replay. Held-out validation requires separate data.

### P6-17 Chronological dataset partitions

Open a verified source in the Dataset Library and choose **Chronological partitions**. Enter the UTC start of validation and testing on the source timeframe grid. Candles belong to train, validation or test by open time. A complete candle can join a bounded window when its close and availability both occur at or before the boundary. Candles opening exactly at a boundary belong to the next window. The test window takes the remaining eligible candles from the source.

The three child versions share a partition identity, explicit cutoffs and the verified parent ID. Each child records its role and the count of excluded rows from its window. Creation requires at least one eligible candle per window. Results permits grid, random and Optuna search on the train version. Any version can run a fixed backtest with its own starting cash and history.

### P6-18 Walk-forward validation

In Results, validate a parameter search space and open **Walk-forward validation**. Choose the lengths of the training and held-out windows in source candles and two to eight folds. Each fold advances by the held-out window length, so consecutive held-out windows have disjoint opens. The training windows can overlap. Complete candles must close and become available by the end of their assigned window.

Each fold replays the eligible training grid and chooses the highest defined net return using its exact ratio. Ties follow canonical candidate order. The chosen parameters run once on that fold’s later held-out version. Every replay starts from the configured cash and receives only its own window’s history. A fold without a defined training objective fails. The job supports up to sixteen replays and uses a source prefix of up to 100,000 candles.

The saved report lists UTC boundaries, gaps and exclusions, the training trial results, the selected parameters and the held-out return and result ID. Review the held-out returns by fold. Each fold has its own starting cash and no positions carry between folds.

### P6-19 Monte Carlo resampling

Open **Monte Carlo resampling** in a completed replay. Set the number of paths, steps per path, returns per block and seed. Each path concatenates randomly sampled overlapping blocks of consecutive equity returns. Blocks preserve the original order and cadence within each block, while joins between sampled blocks are simulated. A block cannot cross a missing return or a nonpositive equity baseline. The final block is truncated at the requested horizon. [Künsch’s moving-block bootstrap paper](https://doi.org/10.1214/aos/1176347265)

Resampling starts equity at one and reports compounded return and peak-to-trough drawdown. Outcomes describe simulations drawn from the selected replay under the assumption that its blocks are representative. The method reuses the fitted strategy’s return history and does not run new trades or model structural changes. The checksum-addressed report records the source result and dataset IDs, settings, usable returns, eligible blocks and every path outcome. Limits are 512 paths, a block of 2–256 returns, a horizon of up to 100,000 steps and two million simulated steps per request.

### P6-20 Statistical uncertainty analysis

Open **Statistical uncertainty** under Monte Carlo resampling and analyze the saved report ID. Results gives the 5th, 50th and 95th percentiles for net return and maximum drawdown using linear interpolation between ordered path outcomes. The central 90% describes variation across simulated paths under the saved block model.

The loss rate counts simulated terminal returns strictly below zero. Its 95% Wilson score interval describes finite Monte Carlo sampling error conditional on the selected replay and resampling model. Real-world outcomes and model uncertainty require additional evidence. The analysis saves the replay and resampling IDs, outcome count, percentile method and loss-rate interval. [Wilson’s score interval paper](https://doi.org/10.1080/01621459.1927.10502953)

### P6-21 Parameter sensitivity analysis

Open **Parameter sensitivity** in Results and select a saved grid, random or Optuna search. The analysis uses original completed trials with defined net returns. For each parameter it groups trials with identical values of every other parameter and compares neighboring observed settings in each group. Return differences use the exact signed net-return ratios and are displayed in percentage points.

The report groups repeated comparisons by parameter and step, showing the median, observed range, matching controls and source result links. The input checks require the same pinned data and replay assumptions. Sparse searches can yield few or no comparable pairs. Each report preserves the search ID and its match counts and can be reproduced from the same saved results.

### P6-22 Component ablation studies

In Results, choose a structured draft or published structured strategy and open **Component ablation**. Enter the ID of a boolean component reachable from entry or exit and choose a fixed true or false output. The variant replaces that component’s output with the selected value. All other components and their wiring, allocation, data, starting cash and execution settings stay fixed. The original definition remains available, along with the variant’s distinct compiled revision.

If the graph needs a numeric constant for the substitute condition, the variant uses one available node slot. The study records both result IDs, fill counts, net returns and maximum drawdowns. Changes are measured as variant minus baseline. The selected fixed output defines the intervention, including when the same component feeds several downstream conditions.

### P6-23 Execution-cost sensitivity

In Results, open **Execution-cost sensitivity** and enter fee and slippage increases in basis points. The baseline uses the current backtest settings. A positive increase creates a scenario for that cost. When both increases are positive, the study adds a combined scenario. Each final cost is capped at 9,999 basis points.

Every scenario replays the same pinned data, strategy, initial cash and risk configuration. Changes in execution cost can change fill quantities, balances and subsequent signals. The report shows settled fees, slippage, total cost, fill count, maximum drawdown and net-return change from baseline. Each scenario links to its own verified replay.

### P6-24 Experiment lineage

Open **Experiment lineage** in Results and inspect a saved job ID. The view shows settings, resource budget, UTC timestamps, retry relationships, original batch trials and stored search parameters. It follows dataset parents and published strategy revisions through their saved manifests. Dataset manifest checks verify recorded identities, while replay opening verifies the underlying market artifact.

The result section verifies the saved artifact checksum and exposes the replay engine build, compiled strategy revision and metric registry where available. Completed study reports link the source replay for each work item. A missing or damaged artifact is labeled unavailable, and the queue and input metadata remain inspectable.

### P6-25 Reusable experiment templates

In Results, open **Experiment templates**, enter the source job ID and save a unique name. The template captures the saved configuration, strategy, resources and dataset identity of one backtest or study. Saving a selected search trial captures that replay’s chosen parameters.

Running a template creates a new experiment under the saved budget. It uses the original dataset unless **Use the current dataset** is selected. This changes the dataset identity in the new job and preserves the recorded strategy and other settings. Experiment lineage shows the template name and its original source job.

### P6-27 Optimisation visualisations

The Pareto view plots net return against maximum drawdown and marks frontier points. The table retains each trial when several share a plotted coordinate. Parameter sensitivity shows return in original trial order, including gaps where a trial has no comparable outcome. Its heatmap lets users choose two axes and a fixed setting for any remaining parameters. Empty cells represent combinations without saved outcomes. Plot points and populated cells open the corresponding replay.

### P6-28 Interrupted-job recovery

Use **Recover** beside an interrupted job in Results or Research Command Centre. Quanta creates a linked job with the saved dataset, strategy, settings and budget. A compatible standalone replay checkpoint is verified against the exact configuration, engine fingerprint and dataset before reuse. If the checkpoint cannot be reused, the job replays the pinned inputs. Successful recovery records which path ran, and the original interrupted row remains in lineage.

An Optuna slot interrupted before candidate selection returns to the queue because its replay has yet to start. Once a candidate has been saved and dispatched, its interrupted attempt remains in the history. Explicit recovery preserves the selected candidate and its result linkage.

An experiment records strategy and component revisions, dataset and instrument versions, time boundaries, engine/build identity, schema versions, parameters, costs, risk, seed, resource/settings context and artifact checksums. Use an immutable input manifest and a status history. Retain failure diagnostics and completed trials. An interrupted job can resume from a compatible checkpoint, or create a new run when input or runtime identity differs.

Use chronological train/validation/test separation and report walk-forward windows and any overlap or gaps. Keep held-out windows out of candidate selection. Disclose objective, trial budget, seed, time and dataset reuse, and how uncertainty is measured. Support constraint-aware grid/random/Optuna search, multi-objective comparisons, parameter sensitivity, ablation and cost stress. Choose dependence-aware resampling for time series where appropriate and label its assumptions. See [tests](TESTING.md) for reference fixtures.


## Interactive historical replay

Open **Historical Replay** in Research, choose a pinned dataset and optionally enter a UTC start. The runtime loads up to 10,000 completed candles by source open and orders their events through the shared market clock. An open event reveals the opening price. A candle’s OHLCV becomes available at its recorded availability time. When an open and one or more candle releases share a timestamp, available closes come first.

The native runtime holds the timeline. **Next event** advances once while paused. **Play** releases events up to the native simulation clock, which advances by 1, 2, 4 or 8 candle intervals per wall-clock second. Pause freezes the current simulation time. Change speed while paused and resume from that time. Restart stops playback and clears the clock and observed events. The document displays the last 16 observed events. A later start opens another window on the same immutable dataset.

The replay candle chart reads up to 240 available closes from the native session. Native rejects requests beyond the current cursor, including requests for a position cleared by restart. It checks market ordering before opening the window. Released candles are plotted by source open time, so a delayed close can appear earlier on the horizontal axis after its availability event. Pending opens appear in the event log with their opening price. The full-history Market Explorer remains a separate research document. The replay status gives the observed count and reports continuation only at window completion.

### Manual simulated trading

Each replay window starts with 10,000 units of the dataset’s quote asset and an empty position. While paused after the first market event, enter a positive base quantity and select **Buy** or **Sell**. The replay accepts one pending market order at a time, with a limit of 256 orders per window. Submission uses the native event cursor and simulation time. The order settles at the next observed open, including an open that follows an observed close at the same timestamp.

The reference spot ledger uses the pinned price tick and quantity step, with zero fees and zero slippage. Quantity rounds down to the market lot size. A fill requires sufficient quote cash for a buy or an existing base position for a sell. Orders still pending at the end of a window are cancelled. Equity uses the last observed open or available close. The ledger shows the requested size, status, timestamps and actual fill size and price. Restarting the window or starting another window creates a fresh account. Orders are held in memory for the current replay.

### Strategy execution during replay

Choose **Buy and hold** or **Published structured strategy** under **Trading** before starting a window. Buy and hold places one entry at the first available close. Published structured strategies use one-minute candles and the built-in component library. The replay pins the selected revision at start. Changes to a draft or publication of a newer revision leave the active window on its pinned version. Run strategies that execute approved Python in Results.

The strategy receives available closes in replay order. An older candle released after a newer close contributes no new trading decision. Orders follow the reference spot rules for the scheduled next open. A missing or already passed open cancels the order. The strategy panel shows the latest decision, balances and up to 32 recent orders. Restarting resets the account and evaluator at the same pinned revision.

### Event and signal stepping

While paused, **Next event** reveals one market event in a manual or strategy window. **Next signal** in a strategy window processes events in availability order and stops on the first new buy or sell decision. It reveals the triggering close and its order. A same-time open remains hidden until it is observed by a later step or playback. If the rest of the window produces no signal, replay advances to the end and reports that outcome.

### Playback breakpoints

Before choosing **Play**, set **Pause on** to an event number, the next open, the next available close, or the next strategy signal. On a match the clock parks at that event. A later event at the same timestamp stays hidden, and an order generated by the matching signal stays pending until its eligible open. The pause setting applies to each playback run. Keep a conditional setting to stop at its next occurrence on resume, choose a later event number, or select **Off** to resume freely. A window with no matching event finishes normally.

### Position and order inspectors

Open **Position details** in either account to inspect the last observed mark, remaining cost basis, position value and unrealized P&L. Use **Inspect** on an order to see its requested size, submission time, status and resolution. A filled order additionally shows its reference and fill prices, quantity, gross value, fee and realized P&L. A pending order gains settlement details only when the eligible open is observed. Restarting clears inspection of the old orders.

### Saved replay sessions

Open **Saved replay sessions**, enter a name and use **Save session** while paused. Each save records the dataset, window start, optional strategy revision, simulation clock, observed event position and manual submissions in the private local catalog. Reopen a checkpoint with **Open session**. Quanta verifies the pinned inputs, reconstructs the account through the saved cursor and opens the window paused. The selected breakpoint and inspector state apply to the live window. Each save creates a separate checkpoint.

### Replay branches

Select a saved checkpoint, enter a new name and choose **Branch selected session**. The branch starts with the same pinned inputs, clock, observed events and manual submissions. Open it and continue independently. A subsequent save from the reopened branch records that branch as its parent. Saved sessions show their source by checkpoint number, and the source remains available to reopen at its original position.

### Manual versus strategy comparison

Save a manual replay and a strategy replay on the same dataset, window start and observed event. In **Saved replay sessions**, choose each and select **Use for comparison**. **Compare saved sessions** reconstructs both accounts and shows their balances, positions, P&L and total submitted orders side by side. Each order ledger can be inspected separately. Comparisons run independently of the active replay window.

### Synthetic market generation

In Market Explorer, open **Generate synthetic market** and set a seed, candle count, starting price in cents, total trend and volatility. Trend and volatility are in basis points. The generator starts at 1 January 2025 UTC and emits up to 10,000 contiguous one-minute SYNTH/USD spot candles. It applies a linear total trend with bounded seeded price variation. Each candle becomes available at its close. The same version and settings publish the same dataset identity.

Quanta labels synthetic input in Market Explorer, Historical Replay and Results. Report exports carry that marker and the original generator settings in the dataset source manifest.

### Scenario templates

Choose **Quiet range**, **Steady rise** or **Volatile decline** in the synthetic market form to copy the template settings. Adjust the settings before generating any dataset. The dataset and report record the template identity and version together with the values used. **Custom scenario** resets the form to its custom defaults.

### Compound market regimes

Enable **Compound regimes** to build a scenario with two to eight sequential regimes. Each regime has its own candle count, total trend and volatility. A later regime can begin after a gap of up to 1,440 missing minutes. Each regime starts from the previous closing price, and no candles are emitted during a gap. The manifest and report retain the full ordered sequence. The total remains bounded to 10,000 candles.

### Deterministic scenario seeds

Open a generated dataset in Market Explorer and select **Verify scenario seed**. Quanta checks the stored dataset, then regenerates the scenario in a temporary catalog using its recorded generator version, seed and settings. Verification succeeds when the regenerated dataset ID matches the published ID. This works for custom, templated and compound scenarios. The verification leaves the published dataset and catalog unchanged.

### Indicator playground

Open a dataset in Market Explorer, expand **Indicator playground** and select a calculation and period. Upper and lower Bollinger bands use Strategy Studio’s two-standard-deviation calculation at eight-decimal precision. Every plotted value requires a contiguous window of completed closes. Hover over a candle to see the selected value and the latest availability timestamp of its window. A gap starts a new warm-up, and paging preserves the calculation for overlapping candles.

Enable **Compare indicator** to overlay a second calculation and period on the same pinned candles. The solid and dashed lines identify the two calculations. The crosshair shows each value and its own availability timestamp or warm-up state. **Chart settings** can save the pair for this dataset version or as a reusable template.
