"""histdata_1m.dst_gap / parse: the US-EU daylight-saving gap correction (2026-12-05). Run: python tests/test_histdata_dst.py"""
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backtest import histdata_1m as H  # noqa: E402


def _zip(lines):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("x.csv", "\n".join(lines) + "\n")
    return b.getvalue()


def test_gap_dates_2026():
    t = pd.to_datetime(["2026-03-06 15:00", "2026-03-09 15:00", "2026-03-27 15:00", "2026-03-30 15:00",
                        "2026-10-23 15:00", "2026-10-26 15:00", "2026-10-30 15:00", "2026-11-02 15:00"]).values
    assert list(H.dst_gap(t)) == [False, True, True, False, False, True, True, False]


def test_no_gap_before_2019():
    t = pd.to_datetime(["2018-03-14 15:00", "2014-03-20 15:00", "2018-10-30 15:00"]).values
    assert not H.dst_gap(t).any()


def test_boundaries_exact():
    # 2026: US on Sun 03-08 07:00 UTC, EU on Sun 03-29 01:00 UTC, EU off Sun 10-25 01:00 UTC, US off Sun 11-01 06:00 UTC
    t = pd.to_datetime(["2026-03-08 06:59", "2026-03-08 07:00", "2026-03-29 00:59", "2026-03-29 01:00",
                        "2026-10-25 00:59", "2026-10-25 01:00", "2026-11-01 05:59", "2026-11-01 06:00"]).values
    assert list(H.dst_gap(t)) == [False, True, True, False, False, True, True, False]


def test_parse_shifts_only_gap_bars():
    # 09:30 New York stamps: a normal summer day (13:30 UTC), a March gap day (true 14:30 UTC, read 13:30 before the fix),
    # a winter day (14:30 UTC) and a 2018 March gap day (no shift: 13:30 UTC)
    z = _zip(["20260601 093000;1;1;1;1;0", "20260316 093000;1;1;1;1;0", "20260115 093000;1;1;1;1;0", "20180316 093000;1;1;1;1;0"])
    d = H.parse(z)
    got = list(pd.to_datetime(d.t, unit="ms").dt.strftime("%m-%d %H:%M"))
    assert got == ["06-01 13:30", "03-16 14:30", "01-15 14:30", "03-16 13:30"], got


if __name__ == "__main__":
    n = 0
    for k, f in list(globals().items()):
        if k.startswith("test_"):
            f()
            n += 1
    print(f"{n} tests passed")
