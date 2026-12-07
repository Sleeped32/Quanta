# Phase 0 risks

These are hypotheses for validation. Actual severity and outcome depend on measured evidence.

| Risk | Investigation | Mitigation to evaluate |
|---|---|---|
| Sway/WebKitGTK fails core interactions | P0-02–P0-05 | The [window checks](RESULTS.md#p0-02--tauri-and-wayland) and [Dockview workspace checks](RESULTS.md#p0-03--dockable-workspace) passed, including one native detached window. The [chart checks](RESULTS.md#p0-04--financial-and-analytical-charts) and [editor checks](RESULTS.md#p0-05--visual-editors-and-canvas) also passed in scope. |
| Large graphs can exhaust the interaction budget | P0-05 and production editor work | Use the [400-node measurements](BENCHMARKS.md#p0-05--strategy-graph-scale-on-sway) as the baseline. Profile domain-specific graphs and large linked canvases before setting production limits. |
| Local IPC can lose a peer or block on a partial message | P0-07–P0-08 | Both transports passed [bounded framing, timeout and disconnect cases](RESULTS.md#p0-07--local-communication). The worker coordinator reused the chosen streams for [recovery](RESULTS.md#p0-08--workers-and-scheduling). |
| Orphan workers or corrupted publication | P0-06–P0-09 | The Python and worker probes verified child reaping and synthetic worker recovery. The storage probe verified publication and catalog recovery at three process-kill boundaries. Physical power-loss and the integration of worker state with the catalog remain open. [Storage evidence](RESULTS.md#p0-09--storage-and-reproducibility) |
| Exchange access or depth is insufficient | P0-10 | The Binance spot archive served both scoped days and their checksums. A separate public spot API matched the opening three candles. Other instruments, intervals and coverage remain unverified. [Evidence](RESULTS.md#p0-10--historical-data-acquisition) |
| Look-ahead, cost or ledger drift invalidates research | P0-11–P0-12 | Independent integer and rational fixtures reconciled the close-to-next-open simulator. An altered future suffix left earlier traces unchanged. Exact fast-engine parity passed for the bounded batch contract. Other execution policies and broader fast support remain open. [Evidence](RESULTS.md#p0-11--reference-engine) |
| OpenCode Go entitlement or model options differ from the public catalog | P0-13 | Native authenticated text streaming passed on Iceman Contributor Free. Reasoning effort and structured output still have mock evidence only. Other account limits and model capabilities may differ. [Runtime evidence](RESULTS.md#p0-13--opencode-go-runtime-integration) |
| Delegated review misses a build requirement | P0-14 | Observed in the first [read-only review](RESULTS.md#p0-14--development-delegation). An undetected requirement can prevent the prototype from building. Codex owns independent builds and feature checks before integrating delegated changes. |

As evidence arrives, add impact, likelihood, mitigation owner, current status and a link to results.
