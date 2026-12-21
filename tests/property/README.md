# Property tests for pipen-poplog

These tests encode general invariants restored by historical bug fixes in `pipen_poplog.py`.
They cover LogsPopulator parsing/residue/max-hit state, percent escaping, cloud refresh/seek,
mounted-filesystem detection, handler flushing, option defaults, level-based message counting,
and missing-logfile handling during job failure.

Run from the worktree root:

```bash
/home/pwwang/github/pipen-poplog/.venv/bin/python -m pytest tests/property -p no:cacheprovider -o addopts="" -q
```

All tests are offline, deterministic, and use Hypothesis (`@given`) with
`@settings(max_examples=50, deadline=None, database=None)`.
`mapping.json` links each test to its primary fix and pre-fix commit; `MAPPING.md` summarizes the mapping.
The suite uses only in-memory fakes/event loops and no network, sleeps, or persistent files.
