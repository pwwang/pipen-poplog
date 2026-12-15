# Mapping - pipen-poplog property tests

- Repo: `pipen-poplog`
- Branch: `property-tests` (base `origin/master`)
- Test command: `/home/pwwang/github/pipen-poplog/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q` (venv python `.../.venv/bin/python`)
- Test count: 12 tests mapping 12 commits; 15 historical commits total

## Per-test invariants

### `tests/property/test_poplog_properties.py::test_none_logfile_populate_returns_empty`
- **Invariant:** Populating a LogsPopulator whose logfile is None returns [] without raising or mutating residue, counter, max_hit, or handler.
- **Primary fix:** `c41fa3dcc0d1a6347fcc13ef66dc29e54b3a7c63`
- **Pre-fix buggy behaviour the test should expose:** Before c41fa3d, populate() called self.logfile.a_exists() unconditionally, so a None logfile raised AttributeError instead of returning [].
- **Related commits:** `c41fa3dcc0d1a6347fcc13ef66dc29e54b3a7c63`
- **Pre-fix commit path:** `1dc559e93c6521c2d7fc880802c4ee77ce628d77`

### `tests/property/test_poplog_properties.py::test_flush_handlers_exposes_named_flush_method`
- **Invariant:** PipenPoplogPlugin exposes the callable _flush_handlers method, flushes each registered handler stream once after the interval elapses, and does not re-flush inside the interval.
- **Primary fix:** `a1129833cb68b3d12f57a05db80ed4d7b3d38999`
- **Pre-fix buggy behaviour the test should expose:** Before a112983, the flush method was misspelled _flush_hanlders, so the correctly named _flush_handlers method did not exist and direct callers failed with AttributeError.
- **Related commits:** `a1129833cb68b3d12f57a05db80ed4d7b3d38999`
- **Pre-fix commit path:** `a728a3fbffb77f7435bd95102bac8ec1536194a9`

### `tests/property/test_poplog_properties.py::test_percent_escaping_in_logged_messages`
- **Invariant:** Polling, max-hit and residue logging escape every percent sign in log messages by doubling it, so literal message text survives logger percent-formatting.
- **Primary fix:** `ba2ed59feaf197cbf396d943323d55d58d209c55`
- **Pre-fix buggy behaviour the test should expose:** Before ba2ed59, literal % sequences in matched messages, max-hit lines and residues were passed unescaped to job.log, so logger %-formatting could interpret or corrupt them.
- **Related commits:** `ba2ed59feaf197cbf396d943323d55d58d209c55`
- **Pre-fix commit path:** `24f35b921f6a0747bc23253e9db67c2c6c3f35ba`

### `tests/property/test_poplog_properties.py::test_cloudpath_refresh_reads_appended_content`
- **Invariant:** For a CloudPath logfile, repeated populate calls refresh cloud cache state and re-read from the tracked offset so appended complete lines are returned in order without duplication or loss.
- **Primary fix:** `74fd7c9515119cef7c6062b2aee7a9fe532eb709`
- **Pre-fix buggy behaviour the test should expose:** Before 74fd7c9, CloudPath populate refreshed cache without force-overwrite and read from the existing handler offset without seeking, so newly appended cloud lines were not seen.
- **Related commits:** `74fd7c9515119cef7c6062b2aee7a9fe532eb709`
- **Pre-fix commit path:** `632b89efc47c1db584de97c1e8b0e91e15700393`

### `tests/property/test_poplog_properties.py::test_mounted_path_detection_uses_filesystem_type`
- **Invariant:** Mount detection classifies paths by the longest matching /proc/mounts entry and its filesystem type, so remote filesystems are flushed while local ext4/tmpfs paths under /mnt are not.
- **Primary fix:** `06fcaf4728102044b8f0a3ad32fe4ea5effd9fec`
- **Pre-fix buggy behaviour the test should expose:** Before 06fcaf4, on_start treated every path starting with /mnt or /mount as remote without inspecting the filesystem type, wrongly flushing local mounts under /mnt.
- **Related commits:** `06fcaf4728102044b8f0a3ad32fe4ea5effd9fec`
- **Pre-fix commit path:** `38e21eb2fd82ba55f4c669af7e5d35713abce663`

### `tests/property/test_poplog_properties.py::test_polling_flushes_each_handler_stream_exactly_once`
- **Invariant:** A polling cycle flushes each registered handler stream exactly once per elapsed interval, without redundant duplicate flush calls.
- **Primary fix:** `8eb7998cc8835a19e893b2897e60f0477cae901f`
- **Pre-fix buggy behaviour the test should expose:** Before 8eb7998, the flush path called stream.flush() twice for each handler stream, producing duplicate flushes on every poll.
- **Related commits:** `8eb7998cc8835a19e893b2897e60f0477cae901f`
- **Pre-fix commit path:** `a8f440d1ea0228f701eb5995fa0000526b96f55b`

### `tests/property/test_poplog_properties.py::test_clear_residues_uses_base_logger_effective_level`
- **Invariant:** Residue counting compares the message level against the underlying base logger effective level rather than the wrapper logger level, while still logging and clearing residue.
- **Primary fix:** `4fb5718edf70ff0b94beff991c8e947f9c3598fb`
- **Pre-fix buggy behaviour the test should expose:** Before 4fb5718, residue counting compared against the wrapper logger's effective level instead of the underlying base logger's level, mis-counting messages.
- **Related commits:** `4fb5718edf70ff0b94beff991c8e947f9c3598fb`
- **Pre-fix commit path:** `42c3bd324481cf1d27b1fda00b7a14d4eda15972`

### `tests/property/test_poplog_properties.py::test_terminal_job_event_clears_and_emits_residue`
- **Invariant:** Terminal job events emit any trailing newline-less residue as a parsed log message and clear it, silently discarding residue that does not match the poplog pattern.
- **Primary fix:** `6b78cb5f85634aec9f318e9c22a86c57422a8cb6`
- **Pre-fix buggy behaviour the test should expose:** Before 6b78cb5, terminal success/failure/kill handling did not emit or clear a trailing partial residue line, silently losing the final message.
- **Related commits:** `6b78cb5f85634aec9f318e9c22a86c57422a8cb6`
- **Pre-fix commit path:** `bef4ee0b96e57e3860dad72b8054667656930436`

### `tests/property/test_poplog_properties.py::test_on_init_setdefault_preserves_supplied_options`
- **Invariant:** on_init preserves user-supplied plugin options via setdefault while filling only missing keys with defaults.
- **Primary fix:** `89900e06d21130fe51bdaec5f568bd77b574e058`
- **Pre-fix buggy behaviour the test should expose:** Before 89900e0, on_init overwrote plugin_opts entries with defaults unconditionally, discarding values supplied from configuration files or the command line.
- **Related commits:** `89900e06d21130fe51bdaec5f568bd77b574e058`
- **Pre-fix commit path:** `caca491dade61bf54a8f3d46d91e16b1346e7623`

### `tests/property/test_poplog_properties.py::test_count_only_messages_at_or_above_effective_level`
- **Invariant:** Polling increments the populated-message counter only for pattern-matching lines whose level is at or above the effective log level, ignoring non-matching noise and lower-level messages.
- **Primary fix:** `623bbb95f0f828f89416d29a2de5d9ae588f45c3`
- **Pre-fix buggy behaviour the test should expose:** Before 623bbb9, the message counter incremented for every matched message regardless of level and had an off-by-one limit threshold, counting messages below poplog_loglevel.
- **Related commits:** `623bbb95f0f828f89416d29a2de5d9ae588f45c3`
- **Pre-fix commit path:** `07b117e7919ac14c66b81a70c57111f837447afe`

### `tests/property/test_poplog_properties.py::test_failed_job_missing_logfile_does_not_raise`
- **Invariant:** A failed job whose log file does not yet exist is handled without raising FileNotFoundError and its residue is still cleared.
- **Primary fix:** `cc3bd004fce8b118112ed3bb93f3405f9a3846ad`
- **Pre-fix buggy behaviour the test should expose:** Before cc3bd00, on_job_failed opened the missing log file without catching FileNotFoundError, raising when the job failed before creating a log file.
- **Related commits:** `cc3bd004fce8b118112ed3bb93f3405f9a3846ad`
- **Pre-fix commit path:** `8dc7d6ba4204ccc7c98c9bbbd91e422d306ec7e6`

### `tests/property/test_poplog_properties.py::test_poplog_max_emits_hit_message_once_and_stops`
- **Invariant:** Once the poplog_max counter threshold is reached, populate emits hit_message exactly once, sets max_hit, and returns [] thereafter; below max (or max=0) it returns all complete lines.
- **Primary fix:** `371d9cd42c69977849cbb71b5f38d6d3c4cebd10`
- **Pre-fix buggy behaviour the test should expose:** Before 371d9cd, poplog_max was not implemented as a total populated-message cap with a one-time hit warning and permanent stop state.
- **Related commits:** `371d9cd42c69977849cbb71b5f38d6d3c4cebd10`
- **Pre-fix commit path:** `6350b139442e34a52410b473acdc7b271c976f00`

## Full per-commit table

| sha | date | module | subject | test / reason |
| --- | --- | --- | --- | --- |
| `c41fa3dcc0d1a6347fcc13ef66dc29e54b3a7c63` | 2026-12-06 | `pipen_poplog.py` | fix: handle case where logfile may be None in LogsPopulator | `tests/property/test_poplog_properties.py::test_none_logfile_populate_returns_empty` |
| `a1129833cb68b3d12f57a05db80ed4d7b3d38999` | 2026-08-21 | `pipen_poplog.py` | fix: correct typo in flush_handlers method name | `tests/property/test_poplog_properties.py::test_flush_handlers_exposes_named_flush_method` |
| `ba2ed59feaf197cbf396d943323d55d58d209c55` | 2026-02-13 | `pipen_poplog.py` | fix: escape percentage signs in log messages to prevent formatting issues | `tests/property/test_poplog_properties.py::test_percent_escaping_in_logged_messages` |
| `c5179a2611007b1f6bf05a76f478e8a9302dfcba` | 2026-01-01 | `pipen_poplog.py` | style: add type hints for residue and content variables in LogsPopulator (fix mypy) | reason: typing/lint/style only - no runtime change |
| `74fd7c9515119cef7c6062b2aee7a9fe532eb709` | 2025-10-15 | `pipen_poplog.py` | fix: improve CloudPath logfile to refresh | `tests/property/test_poplog_properties.py::test_cloudpath_refresh_reads_appended_content` |
| `06fcaf4728102044b8f0a3ad32fe4ea5effd9fec` | 2025-10-15 | `pipen_poplog.py` | Improve mounted path detection with filesystem type checking (#1) | `tests/property/test_poplog_properties.py::test_mounted_path_detection_uses_filesystem_type` |
| `8eb7998cc8835a19e893b2897e60f0477cae901f` | 2025-10-01 | `pipen_poplog.py` | fix: remove redundant flush call in PipenPoplogPlugin | `tests/property/test_poplog_properties.py::test_polling_flushes_each_handler_stream_exactly_once` |
| `4fb5718edf70ff0b94beff991c8e947f9c3598fb` | 2025-09-30 | `pipen_poplog.py` | fix: flush the logger handlers if possible | `tests/property/test_poplog_properties.py::test_clear_residues_uses_base_logger_effective_level` |
| `f2454ea98daeaf5ba260b4251283f99de5b2c7dc` | 2025-09-30 | `-` | style: fix linting issues in tests | reason: tests only |
| `6b78cb5f85634aec9f318e9c22a86c57422a8cb6` | 2025-09-02 | `pipen_poplog.py` | fix: add residue clearing functionality in PipenPoplogPlugin | `tests/property/test_poplog_properties.py::test_terminal_job_event_clears_and_emits_residue` |
| `89900e06d21130fe51bdaec5f568bd77b574e058` | 2025-08-14 | `pipen_poplog.py` | fix: initialize plugin options with defaults to avoid overriding arguments passed from configuration file or command line | `tests/property/test_poplog_properties.py::test_on_init_setdefault_preserves_supplied_options` |
| `623bbb95f0f828f89416d29a2de5d9ae588f45c3` | 2024-04-02 | `pipen_poplog.py` | fix: count only the populated log messages | `tests/property/test_poplog_properties.py::test_count_only_messages_at_or_above_effective_level` |
| `cc3bd004fce8b118112ed3bb93f3405f9a3846ad` | 2024-04-02 | `pipen_poplog.py` | fix: fix when job fails but not log file created yet | `tests/property/test_poplog_properties.py::test_failed_job_missing_logfile_does_not_raise` |
| `371d9cd42c69977849cbb71b5f38d6d3c4cebd10` | 2024-01-13 | `pipen_poplog.py` | fix: make `poplog_max` work for total number of messages to be populated | `tests/property/test_poplog_properties.py::test_poplog_max_emits_hit_message_once_and_stops` |
| `93f63e17fabeade825962eac34de3b93c591c71f` | 2024-01-12 | `-` | fix: change plugin name from log2file to poplog | reason: packaging metadata only - pyproject.toml plugin entry point rename, no runtime module change |

## Pre-fix verification (parent run)

Each test's `pre_fix_commit` was checked out in a temporary git worktree, `tests/property/` was copied there, and the test was run with the repository venv (`PYTHONPATH=<worktree>`). "failed" = an assertion failed on pre-fix code; "errored" = collection/import error because a symbol or API used by the test did not exist yet at the pre-fix commit. Raw results: `tests/property/verification.json`.

| test nodeid | pre-fix commit | result at pre-fix | observed |
|---|---|---|---|
| `tests/property/test_poplog_properties.py::test_none_logfile_populate_returns_empty` | `1dc559e93c6521c2d7fc880802c4ee77ce628d77` | failed (assertion) at pre-fix | E   Failing test case: test_none_logfile_populate_returns_empty( |
| `tests/property/test_poplog_properties.py::test_flush_handlers_exposes_named_flush_method` | `a728a3fbffb77f7435bd95102bac8ec1536194a9` | failed (assertion) at pre-fix | E   Failing test case: test_flush_handlers_exposes_named_flush_method( |
| `tests/property/test_poplog_properties.py::test_percent_escaping_in_logged_messages` | `24f35b921f6a0747bc23253e9db67c2c6c3f35ba` | failed (assertion) at pre-fix | E     At index 0 diff: ('info', '%') != ('info', '%%') |
| `tests/property/test_poplog_properties.py::test_cloudpath_refresh_reads_appended_content` | `632b89efc47c1db584de97c1e8b0e91e15700393` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_mounted_path_detection_uses_filesystem_type` | `38e21eb2fd82ba55f4c669af7e5d35713abce663` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_polling_flushes_each_handler_stream_exactly_once` | `a8f440d1ea0228f701eb5995fa0000526b96f55b` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_clear_residues_uses_base_logger_effective_level` | `42c3bd324481cf1d27b1fda00b7a14d4eda15972` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_terminal_job_event_clears_and_emits_residue` | `bef4ee0b96e57e3860dad72b8054667656930436` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_on_init_setdefault_preserves_supplied_options` | `caca491dade61bf54a8f3d46d91e16b1346e7623` | errored at pre-fix | E   ModuleNotFoundError: No module named 'yunpath' |
| `tests/property/test_poplog_properties.py::test_count_only_messages_at_or_above_effective_level` | `07b117e7919ac14c66b81a70c57111f837447afe` | failed (assertion) at pre-fix | E   Failing test case: test_count_only_messages_at_or_above_effective_level( |
| `tests/property/test_poplog_properties.py::test_failed_job_missing_logfile_does_not_raise` | `8dc7d6ba4204ccc7c98c9bbbd91e422d306ec7e6` | failed (assertion) at pre-fix | E   AttributeError: 'dict' object has no attribute 'poplog_jobs' |
| `tests/property/test_poplog_properties.py::test_poplog_max_emits_hit_message_once_and_stops` | `6350b139442e34a52410b473acdc7b271c976f00` | failed (assertion) at pre-fix | E       # The test always failed when commented parts were varied together. |

Summary: 12 mapped tests; errored: 6, failed (assertion): 6.
