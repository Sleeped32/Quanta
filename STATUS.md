# Quanta status

**7 December 2026.** P3-15 passed. Protective exit policies. [Evidence](docs/validation/PHASE-3.md#p3-15--protective-exit-policies)

| Field | Current value |
|---|---|
| Active phase | Phase 3 — Research Engine (v0.3 Research workstation). |
| Next task | P3-16. [Research Engine tracker](TASKS.md#phase-3--research-engine) |
| Latest verification | All 53 offline research tests passed. Independent threshold fixtures covered flat inventory, stop only, target only, neither level and both levels in one bar. A close-confirmed signal left the account unfilled until a subsequent eligible open. [Evidence](docs/validation/PHASE-3.md#p3-15--protective-exit-policies) |
| Architecture | Validated Dockview, native Inspector, bounded charts, React Flow, Monaco and canvas. The Python lifecycle, IPC, bounded workers and SQLite/Parquet/DuckDB probes passed. Historical Preview reads Parquet through DuckDB. The reference simulator and bounded batch evaluator emit matching strategy, order, fill and equity traces on eligible data. |
| Git | Commit verified work locally and push it to `origin/main` at `git@github.com:Sleeped32/Quanta.git`. |
| Runtime AI | Trading Mentor uses OpenCode Go with GLM-5.3. Authenticated model discovery, live streaming and conversation recall after native restart passed. [Live evidence](docs/validation/PHASE-1.md#authenticated-trading-mentor-check) |
| Development workflow | Codex executes directly. P0-14 remains paused with partial evidence and is outside the Phase 0 exit gate. See [D-31](docs/DECISIONS.md). |
| Phase 0 baseline | `0986925`. The closeout recheck and the original evidence are recorded in [validation results](docs/validation/RESULTS.md#phase-0-closeout). |
| Known evidence gap | The accessible concept chat cuts off several long drafts. Reconstructed details are recorded in the decision log. |

Update this page after each checkpoint with the date, current task, local commit if any, confirmed commands and results, blockers, and the next actionable task. Record new evidence in [Phase 2 validation](docs/validation/PHASE-2.md). The [Phase 1 exit gate](docs/validation/PHASE-1.md#phase-1-exit-gate), [Phase 0 results](docs/validation/RESULTS.md) and [prototype benchmarks](docs/validation/BENCHMARKS.md) preserve earlier evidence.
