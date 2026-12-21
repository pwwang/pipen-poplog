import asyncio
import os
import pytest
from hypothesis import given, settings, strategies as st

from pipen_poplog import LogsPopulator


@given(st.lists(st.text(alphabet="abc", max_size=5), max_size=6))
@settings(max_examples=100, deadline=None)
def test_populator_reconstructs_lines(lines):
    import tempfile
    d = tempfile.mkdtemp()
    lf = os.path.join(d, "log")
    content = ("\n".join(lines) + ("\n" if lines else "")).encode()
    h = len(content) // 2

    async def run():
        out = []
        with open(lf, "wb") as f:
            f.write(content[:h])
        lp = LogsPopulator(lf)
        out += await lp.populate()
        with open(lf, "ab") as f:
            f.write(content[h:])
        out += await lp.populate()
        out += await lp.populate()
        await lp.destroy()
        return out

    assert asyncio.run(run()) == lines


def test_populator_incomplete_line(tmp_path):
    lf = tmp_path / "log"
    lf.write_bytes(b"a\nb")

    async def run():
        lp = LogsPopulator(str(lf))
        out = await lp.populate()
        with open(lf, "ab") as f:
            f.write(b"\nc")
        out += await lp.populate()
        with open(lf, "ab") as f:
            f.write(b"\n")
        out += await lp.populate()
        out += await lp.populate()
        await lp.destroy()
        return out

    assert asyncio.run(run()) == ["a", "b", "c"]


def test_populator_byte_by_byte(tmp_path):
    lf = tmp_path / "log"

    async def run():
        lp = LogsPopulator(str(lf))
        out = []
        for ch in b"x\ny\n":
            with open(lf, "ab") as f:
                f.write(bytes([ch]))
            out += await lp.populate()
        await lp.destroy()
        return out

    assert asyncio.run(run()) == ["x", "y"]


def test_populator_max_hit_once(tmp_path):
    lf = tmp_path / "log"
    lf.write_text("x\n" * 5)

    async def run():
        lp = LogsPopulator(str(lf), max=1, hit_message="STOP")
        lp.increment_counter()
        out1 = await lp.populate()
        out2 = await lp.populate()
        await lp.destroy()
        return out1, out2

    out1, out2 = asyncio.run(run())
    assert out1 == ["STOP"]
    assert out2 == []
