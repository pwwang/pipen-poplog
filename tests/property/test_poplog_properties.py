"""Property tests derived from historical bug fixes in pipen-poplog."""

from __future__ import annotations

import asyncio
import inspect
import logging
import re
from types import SimpleNamespace

from hypothesis import given, settings, strategies as st

import pipen_poplog as mod

SETTINGS = settings(max_examples=50, deadline=None, database=None)
LEVELS = ["debug", "info", "warning", "warn", "error", "critical"]
SAFE_TEXT = "abXY%sd -_üλ"


class CallableBool:
    """Boolean that can also be called, bridging property/method APIs."""

    def __init__(self, value: bool):
        self.value = bool(value)

    def __bool__(self):
        return self.value

    def __call__(self):
        return self.value


class AwaitableList(list):
    """List that can be awaited as well as iterated."""

    def __await__(self):
        yield from ()
        return self


def call_maybe_async(fn, *args, **kwargs):
    async def runner():
        result = fn(*args, **kwargs)
        if inspect.isawaitable(result):
            result = await result
        return result

    return asyncio.run(runner())


def _levelno(level):
    if isinstance(level, str):
        return logging._nameToLevel.get(level.upper(), logging.NOTSET)
    return int(level)


class FakeBaseLogger:
    def __init__(self, level=logging.DEBUG, handlers=None):
        self.level = _levelno(level)
        self.handlers = list(handlers or [])

    def getEffectiveLevel(self):
        return self.level


class FakeLogger:
    def __init__(self, level=logging.DEBUG, base_level=None, handlers=None):
        self.level = _levelno(level)
        self.logger = FakeBaseLogger(
            self.level if base_level is None else base_level, handlers
        )
        self.set_levels = []

    def setLevel(self, level):
        self.set_levels.append(level)
        self.level = _levelno(level)

    def getEffectiveLevel(self):
        return self.level


class FakeStream:
    def __init__(self, name="/tmp/fake.log"):
        self.name = name
        self.flush_calls = 0
        self.closed = False

    def flush(self):
        self.flush_calls += 1

    def fileno(self):
        raise OSError("fake stream has no fileno")

    def close(self):
        self.closed = True


class FakeHandler:
    def __init__(self, name="/tmp/fake.log"):
        self.stream = FakeStream(name)
        self.flush_calls = 0

    def flush(self):
        self.flush_calls += 1


class DecodableStr(str):
    """String that also supports .decode(), compatible with bytes-era code."""

    def decode(self, *args, **kwargs):
        return str(self)


class FakePopulator:
    def __init__(
        self,
        lines=(),
        residue="",
        max_hit=False,
        max_value=0,
        hit_message="max messages reached",
        populate_error=None,
    ):
        self._lines = list(lines)
        self.residue = residue
        self._max_hit = CallableBool(max_hit)
        self.counter = 0
        self.increments = 0
        self.max = max_value
        self.hit_message = hit_message
        self.populate_error = populate_error

    @property
    def max_hit(self):
        return self._max_hit

    def increment_counter(self, n=1):
        self.counter += n
        self.increments += n

    def populate(self):
        if self.populate_error is not None:
            raise self.populate_error
        return AwaitableList(self._lines)


class FakeProc:
    def __init__(self, opts=None):
        self.plugin_opts = dict(opts or {})


class FakeJob:
    def __init__(self, index=0, opts=None, missing_path="/nonexistent-poplog/missing.log"):
        self.index = index
        self.proc = FakeProc(opts)
        self.stdout_file = missing_path
        self.stderr_file = missing_path
        self.logs = []

    def log(self, level, msg, **kwargs):
        self.logs.append((level, msg, kwargs))


def fresh_plugin():
    plugin = mod.PipenPoplogPlugin()
    reset = {
        "populators": {},
        "flushing_handlers": set(),
        "_last_flush_time": 0.0,
        "_job_started_populating": False,
        "handlers": {},
        "residules": {},
        "count": 0,
    }
    for attr, value in reset.items():
        try:
            setattr(plugin, attr, value)
        except (AttributeError, TypeError):
            pass
    return plugin


# ---------------------------------------------------------------------------
# c41fa3d: handle logfile being None in LogsPopulator
# ---------------------------------------------------------------------------


@SETTINGS
@given(
    max_value=st.integers(min_value=0, max_value=10),
    hit_message=st.text(alphabet="ab%ü -_", max_size=20),
    residue=st.binary(max_size=8),
)
def test_none_logfile_populate_returns_empty(max_value, hit_message, residue):
    populator = mod.LogsPopulator(None, max=max_value, hit_message=hit_message)
    populator.residue = residue

    first = call_maybe_async(populator.populate)
    second = call_maybe_async(populator.populate)

    assert first == []
    assert second == []
    assert not bool(populator.max_hit)
    assert populator.counter == 0
    assert populator.residue == residue
    assert populator.handler is None
    call_maybe_async(populator.destroy)
    assert populator.handler is None


# ---------------------------------------------------------------------------
# a112983: _flush_handlers method name typo
# ---------------------------------------------------------------------------


@SETTINGS
@given(
    n=st.integers(min_value=1, max_value=4),
    name=st.text(alphabet="abc/_-.ü", min_size=1, max_size=12),
)
def test_flush_handlers_exposes_named_flush_method(n, name):
    plugin = fresh_plugin()
    assert callable(getattr(plugin, "_flush_handlers", None))

    handlers = [FakeHandler(f"{name}/{i}.log") for i in range(n)]
    plugin.flushing_handlers = set(handlers)
    plugin._last_flush_time = 0.0

    plugin._flush_handlers(1.0)
    assert [h.stream.flush_calls for h in handlers] == [1] * n

    # Calling again inside the interval must not flush again.
    plugin._flush_handlers(3600.0)
    assert [h.stream.flush_calls for h in handlers] == [1] * n


# ---------------------------------------------------------------------------
# ba2ed59: percent signs in log messages must be escaped
# ---------------------------------------------------------------------------


def _escaped(msg: str) -> str:
    return msg.rstrip().replace("%", "%%")


@SETTINGS
@given(
    messages=st.lists(
        st.text(alphabet=SAFE_TEXT, min_size=1, max_size=12),
        min_size=1,
        max_size=4,
    ),
    mode=st.sampled_from(["matched", "hit", "residue"]),
)
def test_percent_escaping_in_logged_messages(messages, mode):
    plugin = fresh_plugin()
    fake_logger = FakeLogger(level=logging.DEBUG)
    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        job = FakeJob(index=0)
        if mode == "matched":
            lines = [f"[PIPEN-POPLOG][INFO] {m}" for m in messages]
            populator = FakePopulator(lines=lines)
            plugin.populators = {0: populator}
            call_maybe_async(plugin.on_job_polling, job, 0)
            expected = [("info", _escaped(m)) for m in messages]
        elif mode == "hit":
            line = messages[0]
            populator = FakePopulator(lines=[line], max_hit=True)
            plugin.populators = {0: populator}
            call_maybe_async(plugin.on_job_polling, job, 0)
            expected = [("warning", line.replace("%", "%%"))]
        else:
            msg = messages[0]
            populator = FakePopulator(
                residue=DecodableStr(f"[PIPEN-POPLOG][INFO] {msg}")
            )
            plugin.populators = {0: populator}
            plugin._clear_residues(job)
            expected = [("info", _escaped(msg))]
    finally:
        mod.logger = old_logger

    assert [(lvl, msg) for lvl, msg, _ in job.logs] == expected
    for _, msg, _ in job.logs:
        if "%" in msg:
            # every percent is doubled in the logger payload
            assert "%%" in msg
            assert re.search(r"(?<!%)%(?!%)", msg) is None


# ---------------------------------------------------------------------------
# 74fd7c9: CloudPath refresh/seek re-reads appended cloud data
# ---------------------------------------------------------------------------


class FakeCloudAsyncHandle:
    def __init__(self, data: bytes):
        self._data = data
        self._pos = 0

    async def seek(self, pos):
        self._pos = pos

    async def read(self):
        out = self._data[self._pos :]
        self._pos = len(self._data)
        return out

    async def tell(self):
        return self._pos

    async def close(self):
        pass


class FakeCloudAsyncCM:
    def __init__(self, data: bytes):
        self._handle = FakeCloudAsyncHandle(data)

    async def __aenter__(self):
        return self._handle

    async def __aexit__(self, *exc):
        return False


class FakeCloudTextHandle:
    def __init__(self, text: str):
        self._text = text
        self._pos = 0

    def flush(self):
        pass

    def read(self):
        out = self._text[self._pos :]
        self._pos = len(self._text)
        return out

    def seek(self, pos):
        self._pos = pos
        return pos

    def tell(self):
        return self._pos


class FakeCloudPath:
    def __init__(self, initial: str):
        self.cloud = initial
        self.cache = initial
        self.force_calls = []

    def _refresh_cache(self, force_overwrite_from_cloud=False):
        self.force_calls.append(force_overwrite_from_cloud)
        if force_overwrite_from_cloud:
            self.cache = self.cloud

    def exists(self):
        return True

    def open(self, mode="r"):
        return FakeCloudTextHandle(self.cache)

    async def a_exists(self):
        return True

    def a_open(self, mode="rb"):
        return FakeCloudAsyncCM(self.cloud.encode())


def _content(lines):
    return "".join(f"{line}\n" for line in lines)


@SETTINGS
@given(
    initial=st.lists(st.text(alphabet=SAFE_TEXT, max_size=8), max_size=3),
    appended=st.lists(st.text(alphabet=SAFE_TEXT, max_size=8), min_size=1, max_size=3),
)
def test_cloudpath_refresh_reads_appended_content(initial, appended):
    plugin_cls_logfile_cls = FakeCloudPath
    had_cloud = hasattr(mod, "CloudPath")
    old_cloud = getattr(mod, "CloudPath", None)
    mod.CloudPath = plugin_cls_logfile_cls
    try:
        cloud = FakeCloudPath(_content(initial))
        populator = mod.LogsPopulator()
        populator.logfile = cloud

        async def scenario():
            first = populator.populate()
            if inspect.isawaitable(first):
                first = await first

            cloud.cloud += _content(appended)

            second = populator.populate()
            if inspect.isawaitable(second):
                second = await second
            return first, second

        first, second = asyncio.run(scenario())
    finally:
        if had_cloud:
            mod.CloudPath = old_cloud
        else:
            delattr(mod, "CloudPath")

    assert first == initial
    assert second == appended


# ---------------------------------------------------------------------------
# 06fcaf4: mounted path detection uses filesystem type / longest mount match
# ---------------------------------------------------------------------------


class FakeResolvedPath:
    def __init__(self, path):
        self.path = str(path)

    def __str__(self):
        return self.path


class FakeMountsReader:
    def __init__(self, mounts):
        self.mounts = list(mounts)

    async def readlines(self):
        return list(self.mounts)


class FakeMountsCM:
    def __init__(self, mounts):
        self.reader = FakeMountsReader(mounts)

    async def __aenter__(self):
        return self.reader

    async def __aexit__(self, *exc):
        return False


class FakePanPath:
    mounts = []

    def __init__(self, path):
        self.path = str(path)

    async def a_resolve(self):
        return FakeResolvedPath(self.path)

    def a_open(self, mode="r", *args, **kwargs):
        return FakeMountsCM(FakePanPath.mounts)


@SETTINGS
@given(extra=st.text(alphabet="abc012-_", min_size=1, max_size=8))
def test_mounted_path_detection_uses_filesystem_type(extra):
    FakePanPath.mounts = [
        "/dev/sda1 / ext4 rw 0 0\n",
        "server:/x /mnt nfs4 rw 0 0\n",
        "tmpfs /mnt/local tmpfs rw 0 0\n",
        "s3fs /mnt/s3 fuse.s3fs rw 0 0\n",
    ]
    paths = {
        "local": f"/mnt/local/{extra}.log",
        "nfs": f"/mnt/remote/{extra}.log",
        "s3": f"/mnt/s3/{extra}.log",
        "tmp": f"/tmp/{extra}.log",
    }
    handlers = {name: FakeHandler(path) for name, path in paths.items()}
    fake_logger = FakeLogger(level=logging.DEBUG, handlers=list(handlers.values()))
    pipen = SimpleNamespace(
        config=SimpleNamespace(
            plugin_opts=SimpleNamespace(poplog_loglevel="info")
        )
    )

    plugin = fresh_plugin()
    old_logger = mod.logger
    had_panpath = hasattr(mod, "PanPath")
    old_panpath = getattr(mod, "PanPath", None)
    mod.logger = fake_logger
    mod.PanPath = FakePanPath
    try:
        call_maybe_async(plugin.on_start, pipen)
    finally:
        mod.logger = old_logger
        if had_panpath:
            mod.PanPath = old_panpath
        else:
            delattr(mod, "PanPath")

    expected = {handlers["nfs"], handlers["s3"]}
    assert set(plugin.flushing_handlers) == expected
    assert handlers["local"] not in plugin.flushing_handlers
    assert handlers["tmp"] not in plugin.flushing_handlers


# ---------------------------------------------------------------------------
# 8eb7998 / 4fb5718: polling flushes each handler stream exactly once
# ---------------------------------------------------------------------------


@SETTINGS
@given(
    messages=st.lists(
        st.text(alphabet=SAFE_TEXT, min_size=1, max_size=8),
        min_size=1,
        max_size=3,
    )
)
def test_polling_flushes_each_handler_stream_exactly_once(messages):
    plugin = fresh_plugin()
    handler = FakeHandler("/tmp/handler.log")
    fake_logger = FakeLogger(level=logging.DEBUG, handlers=[handler])
    lines = [f"[PIPEN-POPLOG][INFO] {m}" for m in messages]
    populator = FakePopulator(lines=lines)
    job = FakeJob(index=0)
    plugin.populators = {0: populator}
    plugin.flushing_handlers = {handler}
    plugin._last_flush_time = 0.0

    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        call_maybe_async(plugin.on_job_polling, job, 0)
    finally:
        mod.logger = old_logger

    assert handler.stream.flush_calls == 1


# ---------------------------------------------------------------------------
# 4fb5718: residue counting uses the underlying base logger level
# ---------------------------------------------------------------------------


@SETTINGS
@given(
    level=st.sampled_from(LEVELS),
    message=st.text(alphabet=SAFE_TEXT, max_size=16),
    thresholds=st.sampled_from([(10, 20), (20, 10), (50, 20), (10, 40)]),
)
def test_clear_residues_uses_base_logger_effective_level(level, message, thresholds):
    wrapper_level, base_level = thresholds
    plugin = fresh_plugin()
    fake_logger = FakeLogger(level=wrapper_level, base_level=base_level)
    residue = DecodableStr(f"[PIPEN-POPLOG][{level.upper()}] {message}")
    populator = FakePopulator(residue=residue)
    job = FakeJob(index=0)
    plugin.populators = {0: populator}

    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        plugin._clear_residues(job)
    finally:
        mod.logger = old_logger

    mapped = {"warn": "warning"}.get(level, level)
    levelno = logging._nameToLevel.get(mapped.upper(), 0)
    assert populator.increments == int(levelno >= base_level)
    assert populator.residue in (b"", "")
    assert [(lvl, msg) for lvl, msg, _ in job.logs] == [
        (mapped, message.rstrip().replace("%", "%%"))
    ]


# ---------------------------------------------------------------------------
# 6b78cb5: terminal job events emit and clear trailing residue
# ---------------------------------------------------------------------------


@SETTINGS
@given(
    level=st.sampled_from(LEVELS),
    message=st.text(alphabet=SAFE_TEXT, max_size=16),
    event=st.sampled_from(["on_job_succeeded", "on_job_failed", "on_job_killed"]),
)
def test_terminal_job_event_clears_and_emits_residue(level, message, event):
    plugin = fresh_plugin()
    fake_logger = FakeLogger(level=logging.DEBUG)
    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        job = FakeJob(index=0)
        residue = DecodableStr(f"[PIPEN-POPLOG][{level.upper()}] {message}")
        populator = FakePopulator(residue=residue)
        plugin.populators = {0: populator}
        method = getattr(plugin, event, None)
        assert callable(method)
        call_maybe_async(method, job)

        # Non-matching residue is discarded silently.
        job2 = FakeJob(index=0)
        populator2 = FakePopulator(residue=DecodableStr("not a poplog line"))
        plugin.populators = {0: populator2}
        call_maybe_async(method, job2)
    finally:
        mod.logger = old_logger

    mapped = {"warn": "warning"}.get(level, level)
    assert [(lvl, msg) for lvl, msg, _ in job.logs] == [
        (mapped, message.rstrip().replace("%", "%%"))
    ]
    assert populator.residue in (b"", "")
    assert populator2.residue in (b"", "")
    assert job2.logs == []


# ---------------------------------------------------------------------------
# 89900e0: plugin option defaults must not override supplied options
# ---------------------------------------------------------------------------

LEGACY_OPTION_KEYS = [
    "poplog_loglevel",
    "poplog_pattern",
    "poplog_jobs",
    "poplog_source",
    "poplog_max",
]


@SETTINGS
@given(
    opts=st.dictionaries(
        keys=st.sampled_from(LEGACY_OPTION_KEYS),
        values=st.one_of(
            st.text(alphabet="abXY[]^() .*%", max_size=12),
            st.integers(min_value=-5, max_value=200),
            st.lists(st.integers(min_value=0, max_value=9), max_size=3),
        ),
        min_size=0,
        max_size=5,
    )
)
def test_on_init_setdefault_preserves_supplied_options(opts):
    plugin = fresh_plugin()
    pipen = SimpleNamespace(config=SimpleNamespace(plugin_opts=dict(opts)))

    call_maybe_async(plugin.on_init, pipen)
    after = pipen.config.plugin_opts

    for key, value in opts.items():
        assert after[key] == value

    for key in LEGACY_OPTION_KEYS:
        assert key in after

    assert after["poplog_loglevel"] == opts.get("poplog_loglevel", "info")
    assert after["poplog_source"] == opts.get("poplog_source", "stdout")
    assert after["poplog_pattern"] == opts.get("poplog_pattern", mod.PATTERN)
    if "poplog_jobs" not in opts:
        assert isinstance(after["poplog_jobs"], (list, tuple))
    if "poplog_max" not in opts:
        assert isinstance(after["poplog_max"], int)


# ---------------------------------------------------------------------------
# 623bbb9: count only populated log messages at/above effective log level
# ---------------------------------------------------------------------------


@st.composite
def log_batches(draw):
    n = draw(st.integers(min_value=1, max_value=6))
    batch = []
    for _ in range(n):
        if draw(st.booleans()):
            level = draw(st.sampled_from(LEVELS))
            message = draw(st.text(alphabet=SAFE_TEXT, max_size=8))
            batch.append(("log", level, message))
        else:
            noise = draw(st.text(alphabet="abXY [Debug]%_", min_size=1, max_size=12))
            batch.append(("junk", noise, None))
    return batch


@SETTINGS
@given(
    batch=log_batches(),
    threshold=st.sampled_from([0, 10, 20, 30, 40, 50]),
)
def test_count_only_messages_at_or_above_effective_level(batch, threshold):
    plugin = fresh_plugin()
    fake_logger = FakeLogger(level=threshold)
    lines = []
    expected_count = 0
    expected_logs = 0
    for kind, a, b in batch:
        if kind == "log":
            line = f"[PIPEN-POPLOG][{a.upper()}] {b}"
            lines.append(line)
            mapped = {"warn": "warning"}.get(a, a)
            levelno = logging._nameToLevel.get(mapped.upper(), 0)
            expected_count += int(levelno >= threshold)
            expected_logs += 1
        else:
            lines.append(f"noise {b}")

    populator = FakePopulator(lines=lines)
    job = FakeJob(index=0)
    plugin.populators = {0: populator}

    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        call_maybe_async(plugin.on_job_polling, job, 0)
    finally:
        mod.logger = old_logger

    assert populator.increments == expected_count
    assert len(job.logs) == expected_logs


# ---------------------------------------------------------------------------
# cc3bd00: failed job without a log file must not raise
# ---------------------------------------------------------------------------


@SETTINGS
@given(message=st.text(alphabet=SAFE_TEXT, max_size=12))
def test_failed_job_missing_logfile_does_not_raise(message):
    plugin = fresh_plugin()
    fake_logger = FakeLogger(level=logging.DEBUG)
    opts = {
        "poplog_loglevel": "info",
        "poplog_pattern": mod.PATTERN,
        "poplog_jobs": [0],
        "poplog_source": "stdout",
        "poplog_max": 99,
    }
    job = FakeJob(index=0, opts=opts)
    populator = None
    if hasattr(plugin, "populators"):
        populator = FakePopulator(
            residue=DecodableStr(f"[PIPEN-POPLOG][INFO] {message}"),
            populate_error=FileNotFoundError("log file not created yet"),
        )
        plugin.populators = {0: populator}

    old_logger = mod.logger
    mod.logger = fake_logger
    try:
        method = plugin.on_job_failed
        if hasattr(plugin, "populators"):
            call_maybe_async(method, job)
        else:
            # Legacy plugin API: on_job_failed(proc, job)
            call_maybe_async(method, job.proc, job)
    finally:
        mod.logger = old_logger

    if populator is not None:
        assert populator.residue in (b"", "")
        assert any(
            msg == message.rstrip().replace("%", "%%")
            for _, msg, _ in job.logs
        )


# ---------------------------------------------------------------------------
# 371d9cd: poplog_max caps total populated messages and emits hit once
# ---------------------------------------------------------------------------


class FakeBinaryHandle:
    def __init__(self, data: bytes):
        self._data = data
        self._pos = 0

    async def read(self):
        out = self._data[self._pos :]
        self._pos = len(self._data)
        return out

    async def close(self):
        pass


class FakeOpenCM:
    def __init__(self, handle):
        self._handle = handle

    async def __aenter__(self):
        return self._handle

    async def __aexit__(self, *exc):
        return False


class FakeBinaryLogFile:
    def __init__(self, data: bytes):
        self.data = data

    async def a_exists(self):
        return True

    def a_open(self, mode="rb"):
        return FakeOpenCM(FakeBinaryHandle(self.data))


@SETTINGS
@given(
    max_value=st.integers(min_value=0, max_value=6),
    counter=st.integers(min_value=0, max_value=8),
    lines=st.lists(st.text(alphabet=SAFE_TEXT, max_size=8), max_size=4),
    hit_message=st.text(alphabet="max %sü -", max_size=15),
)
def test_poplog_max_emits_hit_message_once_and_stops(
    max_value, counter, lines, hit_message
):
    content = ("\n".join(lines) + "\n").encode() if lines else b""
    logfile = FakeBinaryLogFile(content)
    populator = mod.LogsPopulator(
        logfile, max=max_value, hit_message=hit_message
    )
    populator.counter = counter

    async def maybe_await(value):
        if inspect.isawaitable(value):
            return await value
        return value

    async def scenario():
        first = await maybe_await(populator.populate())
        if max_value > 0 and counter >= max_value:
            assert first == [hit_message]
            assert bool(populator.max_hit)
            second = await maybe_await(populator.populate())
            assert second == []
            assert bool(populator.max_hit)
            assert populator.counter == counter
        else:
            assert first == content.decode().splitlines()
            assert not bool(populator.max_hit)
            populator.increment_counter(len(first))
            third = await maybe_await(populator.populate())
            if max_value > 0 and populator.counter >= max_value:
                assert third == [hit_message]
                assert bool(populator.max_hit)
                fourth = await maybe_await(populator.populate())
                assert fourth == []
            else:
                assert third == []
                assert not bool(populator.max_hit)
        await populator.destroy()

    asyncio.run(scenario())
