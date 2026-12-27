import pandas as pd

from ttc.pipeline import last_full_month


def newest(**days):
    rows = [("2026-10-31", kind) for kind in days] + [(day, kind) for kind, day in days.items()]
    return pd.DataFrame(rows, columns=["date", "kind"])


def test_a_month_counts_when_all_four_files_have_it():
    end = "2026-11-30 00:00:00"
    assert str(last_full_month(newest(bus=end, streetcar=end, subway=end, lrt=end))) == "2026-11"
    # The subway file is replaced last.
    old = newest(bus=end, streetcar=end, subway="2026-10-31", lrt=end)
    assert str(last_full_month(old)) == "2026-10"


def test_a_month_that_is_not_over_does_not_count():
    assert str(last_full_month(newest(bus="2026-11-30", subway="2026-11-15"))) == "2026-10"
    # Two new light rail lines can go a day without a delay.
    assert str(last_full_month(newest(bus="2026-11-30", lrt="2026-11-29"))) == "2026-11"
