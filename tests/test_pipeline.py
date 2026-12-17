"""Each Snowpark transform is checked against the same numbers computed with plain pandas."""
import datetime as dt
import hashlib

import pandas as pd
import pytest
from snowflake.snowpark import functions as F

from snowday import pipeline as P

from .conftest import ROOT


def test_raw_file_is_the_published_noaa_extract():
    # sha1 of data/weather.csv as shipped in the vega-datasets 3.3.1 npm package
    assert hashlib.sha1((ROOT / "data/raw/weather.csv").read_bytes()).hexdigest() == "33e7508566f8147b72480e4d9d123bf60dca9fab"


def test_daily_flags(daily_df, raw_pd):
    got = P.to_frame(daily_df)
    assert len(got) == len(raw_pd) == 2922
    assert int(got.IS_SNOW.sum()) == int((raw_pd.weather == "snow").sum())
    assert int(got.IS_FROST.sum()) == int((raw_pd.temp_min <= 0).sum())
    assert int(got.IS_ICE_DAY.sum()) == int((raw_pd.temp_max <= 0).sum())
    assert int(got.IS_WET.sum()) == int((raw_pd.precipitation > 0).sum())


@pytest.mark.parametrize("day,winter", [(dt.date(2013, 12, 31), 2013), (dt.date(2014, 1, 5), 2013),
                                         (dt.date(2014, 2, 28), 2013), (dt.date(2014, 3, 1), None)])
def test_winter_label(daily_df, day, winter):
    row = daily_df.filter(F.col("DAY") == day).select("WINTER_START").collect()[0]
    assert (None if pd.isna(row[0]) else int(row[0])) == winter


def test_monthly_summary_matches_pandas(daily_df, raw_pd):
    got = P.to_frame(P.monthly_summary(daily_df)).sort_values(["LOCATION", "YEAR", "MONTH"]).reset_index(drop=True)
    exp = (raw_pd.assign(snow=raw_pd.weather.eq("snow").astype(int), frost=raw_pd.temp_min.le(0).astype(int))
           .groupby(["location", "year", "month"])
           .agg(days=("date", "size"), snow=("snow", "sum"), frost=("frost", "sum"), precip=("precipitation", "sum"))
           .reset_index())
    assert len(got) == len(exp) == 96
    assert got.SNOW_DAYS.astype(int).tolist() == exp.snow.tolist()
    assert got.FROST_DAYS.astype(int).tolist() == exp.frost.tolist()
    assert got.PRECIP_MM.round(3).tolist() == exp.precip.round(3).tolist()


def test_winter_summary_matches_pandas(daily_df, raw_pd):
    got = P.to_frame(P.winter_summary(daily_df))
    w = raw_pd[raw_pd.month.isin([12, 1, 2])].copy()
    w["winter"] = w.year.where(w.month == 12, w.year - 1)
    w["snow_precip"] = w.precipitation.where(w.weather == "snow", 0.0)
    exp = w.assign(snow=w.weather.eq("snow").astype(int)).groupby(["location", "winter"]).agg(
        days=("date", "size"), snow=("snow", "sum"), coldest=("temp_min", "min"),
        snow_precip=("snow_precip", "sum")).reset_index()
    got = got.sort_values(["LOCATION", "WINTER_START"]).reset_index(drop=True)
    assert got.SNOW_DAYS.astype(int).tolist() == exp.snow.tolist()
    assert got.DAYS.astype(int).tolist() == exp.days.tolist()
    assert got.COLDEST_TMIN_C.tolist() == exp.coldest.tolist()
    assert got.SNOW_DAY_PRECIP_MM.round(3).tolist() == exp.snow_precip.round(3).tolist()
    assert got[got.FULL_WINTER == 1].WINTER_START.astype(int).unique().tolist() == [2012, 2013, 2014]


def pandas_streaks(raw_pd, city):
    days = sorted(raw_pd[(raw_pd.location == city) & (raw_pd.temp_min <= 0)].date.dt.date)
    runs, start, prev = [], None, None
    for d in days:
        if prev is not None and (d - prev).days == 1:
            prev = d
            continue
        if start is not None:
            runs.append((start, prev))
        start = prev = d
    if start is not None:
        runs.append((start, prev))
    return [(s, e, (e - s).days + 1) for s, e in runs if (e - s).days + 1 >= 3]


@pytest.mark.parametrize("city", ["New York", "Seattle"])
def test_freeze_streaks_match_a_plain_loop(daily_df, raw_pd, city):
    got = P.to_frame(P.freeze_streaks(daily_df))
    got = got[got.LOCATION == city].sort_values("START_DAY")
    exp = pandas_streaks(raw_pd, city)
    assert [(r.START_DAY, r.END_DAY, int(r.DAYS)) for r in got.itertuples()] == exp


def test_snow_chance_covers_training_years_only(daily_df, raw_pd):
    got = P.to_frame(P.snow_chance(daily_df))
    train = raw_pd[raw_pd.year <= 2014]
    assert int(got.DAYS.sum()) == len(train) == 2192
    assert int(got.SNOW_DAYS.sum()) == int((train.weather == "snow").sum())
    assert ((got.SNOW_SHARE >= 0) & (got.SNOW_SHARE <= 1)).all()


@pytest.mark.parametrize("threshold", [0, 4, 6, 8])
def test_rule_counts_match_pandas(session, daily_df, raw_pd, threshold):
    train = P.materialize(daily_df.filter(F.col("YEAR").isin([2012, 2013, 2014])), "T_TRAIN")
    got = P.rule_counts(train, threshold)
    t = raw_pd[raw_pd.year <= 2014]
    pred = (t.precipitation > 0) & (t.temp_max <= threshold)
    snow = t.weather == "snow"
    assert (got["tp"], got["fp"], got["fn"]) == (int((pred & snow).sum()), int((pred & ~snow).sum()), int((~pred & snow).sum()))


def test_threshold_is_picked_on_training_years_and_scored_on_2015(daily_df):
    ev = P.snow_rule_eval(daily_df)
    train = ev[ev.split.str.startswith("train")]
    test = ev[ev.split.str.startswith("test")].iloc[0]
    assert test.threshold_c == train.loc[train.f1.idxmax(), "threshold_c"]
    assert test.days == 730


def test_tiny_hand_made_table(session):
    """Three days in one city, worked out by hand."""
    pdf = pd.DataFrame({
        "LOCATION": ["X"] * 3,
        "DATE": [dt.date(2013, 12, 31), dt.date(2014, 1, 1), dt.date(2014, 1, 2)],
        "PRECIPITATION": [2.0, 0.0, 5.0], "TEMP_MAX": [1.0, -1.0, 3.0], "TEMP_MIN": [-3.0, -5.0, -1.0],
        "WIND": [1.0, 2.0, 3.0], "WEATHER": ["snow", "sun", "snow"],
    })
    raw = session.create_dataframe(pdf)
    d = P.materialize(P.daily(raw), "TINY")
    s = P.freeze_streaks(d).collect()
    assert [(r.START_DAY, r.END_DAY, r.DAYS) for r in s] == [(dt.date(2013, 12, 31), dt.date(2014, 1, 2), 3)]
    w = P.winter_summary(d).collect()
    assert [(r.WINTER_START, r.SNOW_DAYS, r.ICE_DAYS) for r in w] == [(2013, 2, 1)]
