"""Shows why pipeline.materialize() and pipeline.to_frame() exist, and why one SUM multiplies.

In snowflake-snowpark-python 1.60.0 local testing, an aggregate with a compound IFF over a
filtered DataFrame that has not been saved returned NaN. Saving the filtered rows first gives
the right answer. If a later Snowpark release fixes this, the first test starts passing
(it is marked xfail, not strict) and materialize() can go.
"""
import pytest
from snowflake.snowpark import functions as F

from snowday import pipeline as P


def tp_count(df):
    pred = (F.col("IS_WET") == 1) & (F.col("TMAX_C") <= 2) & (F.col("IS_SNOW") == 1)
    return df.select(F.sum(F.iff(pred, 1, 0)).alias("TP")).collect()[0]["TP"]


@pytest.mark.xfail(reason="Snowpark 1.60.0 local testing: aggregate over an unsaved filter returns NaN", strict=False)
def test_unsaved_filter(daily_df):
    assert tp_count(daily_df.filter(F.col("YEAR") <= 2014)) == 24


def test_saved_filter(daily_df):
    assert tp_count(P.materialize(daily_df.filter(F.col("YEAR") <= 2014), "Q_TRAIN")) == 24


KEYS = ["LOCATION", "YEAR", "MONTH"]


def first_month(rows):
    return rows[0]


@pytest.mark.xfail(reason="Snowpark 1.60.0 local testing: to_pandas() after sort keeps values in the old order", strict=False)
def test_to_pandas_after_sort(daily_df):
    m = daily_df.group_by(*KEYS).agg(F.sum("IS_SNOW").alias("SNOW")).sort(*KEYS)
    row = m.to_pandas().iloc[0]
    assert (row.LOCATION, int(row.YEAR), int(row.MONTH), int(row.SNOW)) == ("New York", 2012, 1, 6)


def test_collect_after_sort(daily_df):
    m = daily_df.group_by(*KEYS).agg(F.sum("IS_SNOW").alias("SNOW")).sort(*KEYS)
    row = P.to_frame(m).iloc[0]
    assert (row.LOCATION, int(row.YEAR), int(row.MONTH), int(row.SNOW)) == ("New York", 2012, 1, 6)


@pytest.mark.xfail(reason="Snowpark 1.60.0 local testing: IFF returning a column inside a grouped SUM gives NaN", strict=False)
def test_iff_column_in_grouped_sum(daily_df):
    m = daily_df.group_by("LOCATION").agg(F.sum(F.iff(F.col("IS_SNOW") == 1, F.col("PRECIP_MM"), F.lit(0.0))).alias("P"))
    got = {r.LOCATION: r.P for r in m.collect()}
    assert round(got["Seattle"], 1) == 222.4


def test_product_in_grouped_sum(daily_df):
    winter = P.materialize(daily_df.filter(F.col("WINTER_START").is_not_null()), "Q_WINTER")
    m = winter.group_by("LOCATION", "WINTER_START").agg(F.sum(F.col("PRECIP_MM") * F.col("IS_SNOW")).alias("P"))
    got = {(r.LOCATION, int(r.WINTER_START)): r.P for r in m.collect()}
    assert round(got[("New York", 2013)], 1) == 161.2
