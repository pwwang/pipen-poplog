# Implicit invariants — `pipen-poplog`

Scope: `pipen-poplog` incremental log line population and max-message limiting. The public plugin is a process-wide singleton.

Status legend: **proven** = step-by-step argument from cited lines (plus tests where noted); **argued-only** = argued from cited lines and/or a bounded hypothesis search, not a proof; **counterexample found** = minimized failing case saved as an `xfail` test in `tests/test_invariants.py`; **unverified** = not established.

| ID | Invariant | Location | Status | Opt-relevant | Evidence |
|----|-----------|----------|--------|--------------|----------|
| INV-1 | `LogsPopulator.populate` reconstructs the exact newline-separated lines of an append-only byte file, buffering an incomplete trailing line in `residue` | `pipen_poplog.py:120-150` | proven | No | Argument: bytes since last read are prepended with `residue` (135,139); `endswith(b'\n')` decides whether the last split line is complete (142-148): if terminated, `residue=b''`, else pop last partial line. Every returned line was newline-terminated. Passing hypothesis test `test_populator_reconstructs_lines` (100 generated cases, 3-phase writes) and deterministic byte-at-a-time test. |
| INV-2 | A trailing line without newline is not emitted until completed (or explicitly flushed at job end by `_clear_residues`) | `pipen_poplog.py:142-150, 285-314` | proven | No | Argument: lines 145-148 keep the unterminated last element in `residue` instead of returning it; `_clear_residues` decodes/clears residue and logs it if it matches the pattern (298-313). Deterministic test `test_populator_incomplete_line`. |
| INV-3 | The max-message notice is emitted at most once, and no further lines are emitted after `max_hit` | `pipen_poplog.py:120-126, 302, 416-419` | proven | No | Argument: when `counter >= max > 0`, sets `_max_hit=True` and returns `[hit_message]` (124-126); subsequent `populate` returns `[]` at line 121-122; polling breaks after logging the notice when `max_hit` (416-419). Deterministic test `test_populator_max_hit_once`. |
| INV-4 | The plugin is safe for multiple concurrent pipelines in one interpreter (singleton state is shared) | `pipen_poplog.py:26-51, 158-181, 363-396` | argued-only | YES — singleton plugin holds `populators` keyed by job.index only (not pipeline/proc), a shared `_job_started_populating` flag, and flushing handlers | Argument: `metaclass=Singleton` (158); `populators` keyed by `job.index` in `on_job_started` (386-395); `_job_started_populating` is reset per `on_proc_create` (359-361) but shared across pipelines. Sequential pipelines call `on_proc_done` which clears populators (458-462), so the risk is concurrent/overlapping pipelines. Argued-only; not reproduced. |

## Details
### INV-1
- Invariant: `LogsPopulator.populate` reconstructs the exact newline-separated lines of an append-only byte file, buffering an incomplete trailing line in `residue`
- Location: `pipen_poplog.py:120-150`
- Status: **proven**
- Optimization relevance: No
- Evidence: Argument: bytes since last read are prepended with `residue` (135,139); `endswith(b'\n')` decides whether the last split line is complete (142-148): if terminated, `residue=b''`, else pop last partial line. Every returned line was newline-terminated. Passing hypothesis test `test_populator_reconstructs_lines` (100 generated cases, 3-phase writes) and deterministic byte-at-a-time test.

### INV-2
- Invariant: A trailing line without newline is not emitted until completed (or explicitly flushed at job end by `_clear_residues`)
- Location: `pipen_poplog.py:142-150, 285-314`
- Status: **proven**
- Optimization relevance: No
- Evidence: Argument: lines 145-148 keep the unterminated last element in `residue` instead of returning it; `_clear_residues` decodes/clears residue and logs it if it matches the pattern (298-313). Deterministic test `test_populator_incomplete_line`.

### INV-3
- Invariant: The max-message notice is emitted at most once, and no further lines are emitted after `max_hit`
- Location: `pipen_poplog.py:120-126, 302, 416-419`
- Status: **proven**
- Optimization relevance: No
- Evidence: Argument: when `counter >= max > 0`, sets `_max_hit=True` and returns `[hit_message]` (124-126); subsequent `populate` returns `[]` at line 121-122; polling breaks after logging the notice when `max_hit` (416-419). Deterministic test `test_populator_max_hit_once`.

### INV-4
- Invariant: The plugin is safe for multiple concurrent pipelines in one interpreter (singleton state is shared)
- Location: `pipen_poplog.py:26-51, 158-181, 363-396`
- Status: **argued-only**
- Optimization relevance: YES — singleton plugin holds `populators` keyed by job.index only (not pipeline/proc), a shared `_job_started_populating` flag, and flushing handlers
- Evidence: Argument: `metaclass=Singleton` (158); `populators` keyed by `job.index` in `on_job_started` (386-395); `_job_started_populating` is reset per `on_proc_create` (359-361) but shared across pipelines. Sequential pipelines call `on_proc_done` which clears populators (458-462), so the risk is concurrent/overlapping pipelines. Argued-only; not reproduced.
