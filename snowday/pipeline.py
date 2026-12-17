"""The Snow Day pipeline: every transform is a Snowpark DataFrame operation.

Tables made (names as they would be in Snowflake):

    RAW_WEATHER      the NOAA daily observations as loaded
    DAILY_WEATHER    one row per city and day, with flags for snow, frost and rain
    MONTHLY_SUMMARY  snow days, frost days and rain per city and month
    WINTER_SUMMARY   the same per winter (December to February; FULL_WINTER marks the 3 complete ones)
    FREEZE_STREAKS   runs of 3 or more days in a row with a low at or below 0 C
    SNOW_CHANCE      share of days with snow by daily high and rain/no rain (2012-2014 only)
    SNOW_RULE_EVAL   a "wet and high at or below T" snow rule: T picked on 2012-2014, scored on 2015

Run it:  python -m snowday.pipeline   (writes CSV files to data/out and site/data)
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib

import pandas as pd
from snowflake.snowpark import DataFrame, Session, Window
from snowflake.snowpark import functions as F

ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_CSV = ROOT / "data" / "raw" / "weather.csv"
TRAIN_YEARS = (2012, 2013, 2014)
TEST_YEAR = 2015
THRESHOLDS = list(range(-2, 11))  # candidate daily highs in C for the snow rule

# Bands for the daily high, in C. Each band is (label, low exclusive, high inclusive).
TMAX_BANDS = [
    ("1: 0 or below", None, 0.0),
    ("2: above 0 to 2", 0.0, 2.0),
    ("3: above 2 to 4", 2.0, 4.0),
    ("4: above 4 to 6", 4.0, 6.0),
    ("5: above 6 to 10", 6.0, 10.0),
    ("6: above 10", 10.0, None),
]


def materialize(df: DataFrame, name: str) -> DataFrame:
    """Saves a DataFrame as a table and reads it back.

    Used after every filter. In Snowpark local testing (1.60.0) an aggregate with a
    compound IFF over a filtered, not yet saved DataFrame returned NaN or wrong counts
    (tests/test_local_testing_quirk.py shows it). Saving the filtered rows first gives
    the same numbers as plain pandas. In Snowflake this step is a transient table.
    """
    df.write.save_as_table(name, mode="overwrite", table_type="transient")
    return df.session.table(name)


def to_frame(df: DataFrame) -> pd.DataFrame:
    """Rows of a Snowpark DataFrame as pandas, built from collect().

    In Snowpark 1.60.0 local testing, to_pandas() on a sorted aggregate returned the key
    columns in sorted order but the value columns in the old order (tests/test_local_testing_quirk.py).
    collect() keeps each row together.
    """
    rows = df.collect()
    return pd.DataFrame([r.as_dict() for r in rows], columns=df.columns)


def load_raw(session: Session, csv_path: pathlib.Path = RAW_CSV) -> DataFrame:
    """Loads the CSV into RAW_WEATHER. In Snowflake this is sql/01_setup.sql (PUT + COPY INTO)."""
    pdf = pd.read_csv(csv_path, encoding="utf-8")
    pdf.columns = [c.upper() for c in pdf.columns]
    pdf["DATE"] = pd.to_datetime(pdf["DATE"]).dt.date
    session.create_dataframe(pdf).write.save_as_table("RAW_WEATHER", mode="overwrite")
    return session.table("RAW_WEATHER")


def daily(raw: DataFrame) -> DataFrame:
    month = F.date_part("month", F.col("DATE"))
    year = F.date_part("year", F.col("DATE"))
    return raw.select(
        F.col("LOCATION"),
        F.col("DATE").alias("DAY"),
        year.alias("YEAR"),
        month.alias("MONTH"),
        # A winter is named by the year its December falls in: Dec 2013 + Jan/Feb 2014 = winter 2013.
        F.when(month == 12, year).when(month <= 2, year - 1).otherwise(F.lit(None)).alias("WINTER_START"),
        F.col("PRECIPITATION").alias("PRECIP_MM"),
        F.col("TEMP_MAX").alias("TMAX_C"),
        F.col("TEMP_MIN").alias("TMIN_C"),
        F.col("WIND").alias("WIND_MS"),
        F.col("WEATHER"),
        F.iff(F.col("WEATHER") == "snow", 1, 0).alias("IS_SNOW"),
        F.iff(F.col("TEMP_MIN") <= 0, 1, 0).alias("IS_FROST"),
        F.iff(F.col("TEMP_MAX") <= 0, 1, 0).alias("IS_ICE_DAY"),
        F.iff(F.col("PRECIPITATION") > 0, 1, 0).alias("IS_WET"),
    )


def monthly_summary(d: DataFrame) -> DataFrame:
    return (
        d.group_by("LOCATION", "YEAR", "MONTH")
        .agg(
            F.count("*").alias("DAYS"),
            F.sum("IS_SNOW").alias("SNOW_DAYS"),
            F.sum("IS_FROST").alias("FROST_DAYS"),
            F.sum("IS_ICE_DAY").alias("ICE_DAYS"),
            F.sum("PRECIP_MM").alias("PRECIP_MM"),
            F.avg("TMAX_C").alias("AVG_TMAX_C"),
            F.avg("TMIN_C").alias("AVG_TMIN_C"),
        )
        .sort("LOCATION", "YEAR", "MONTH")
    )


def winter_summary(d: DataFrame) -> DataFrame:
    return (
        materialize(d.filter(F.col("WINTER_START").is_not_null()), "WINTER_DAYS")
        .group_by("LOCATION", "WINTER_START")
        .agg(
            F.count("*").alias("DAYS"),
            F.sum("IS_SNOW").alias("SNOW_DAYS"),
            F.sum("IS_FROST").alias("FROST_DAYS"),
            F.sum("IS_ICE_DAY").alias("ICE_DAYS"),
            F.min("TMIN_C").alias("COLDEST_TMIN_C"),
            # PRECIP_MM * IS_SNOW, not IFF(IS_SNOW = 1, PRECIP_MM, 0): in Snowpark 1.60.0 local testing
            # the IFF form gave NaN for most winters when run from this pipeline. Both forms mean the
            # same in Snowflake; tests/test_pipeline.py checks this column against pandas.
            F.sum(F.col("PRECIP_MM") * F.col("IS_SNOW")).alias("SNOW_DAY_PRECIP_MM"),
        )
        # The data starts in January 2012 and ends in December 2015, so winters 2011 and 2015 are partial.
        .with_column("FULL_WINTER", F.iff(F.col("DAYS") >= 90, 1, 0))
        .sort("LOCATION", "WINTER_START")
    )


def freeze_streaks(d: DataFrame, min_days: int = 3) -> DataFrame:
    """Runs of consecutive frost days. Days in one run share DAY minus their row number."""
    w = Window.partition_by("LOCATION").order_by("DAY")
    frost = materialize(d.filter(F.col("IS_FROST") == 1), "FROST_DAYS").with_column("RN", F.row_number().over(w))
    frost = frost.with_column("RUN_KEY", F.dateadd("day", -F.col("RN"), F.col("DAY")))
    runs = frost.group_by("LOCATION", "RUN_KEY").agg(
        F.min("DAY").alias("START_DAY"),
        F.max("DAY").alias("END_DAY"),
        F.count("*").alias("DAYS"),
        F.min("TMIN_C").alias("COLDEST_TMIN_C"),
    )
    return (
        runs.filter(F.col("DAYS") >= min_days)
        .select("LOCATION", "START_DAY", "END_DAY", "DAYS", "COLDEST_TMIN_C")
        .sort(F.col("DAYS").desc(), "LOCATION", "START_DAY")
    )


def _band(col):
    expr = None
    for label, lo, hi in TMAX_BANDS:
        cond = None
        if lo is not None:
            cond = col > lo
        if hi is not None:
            cond = (col <= hi) if cond is None else (cond & (col <= hi))
        expr = F.when(cond, F.lit(label)) if expr is None else expr.when(cond, F.lit(label))
    return expr


def snow_chance(d: DataFrame) -> DataFrame:
    train = materialize(d.filter(F.col("YEAR").isin(list(TRAIN_YEARS))), "TRAIN_DAYS")
    return (
        train.with_column("TMAX_BAND", _band(F.col("TMAX_C")))
        .group_by("TMAX_BAND", "IS_WET")
        .agg(F.count("*").alias("DAYS"), F.sum("IS_SNOW").alias("SNOW_DAYS"))
        .with_column("SNOW_SHARE", F.col("SNOW_DAYS") / F.col("DAYS"))
        .sort("TMAX_BAND", "IS_WET")
    )


def rule_counts(d: DataFrame, threshold: float) -> dict:
    """True/false positives and false negatives of: snow if wet and daily high <= threshold."""
    pred = (F.col("IS_WET") == 1) & (F.col("TMAX_C") <= threshold)
    row = d.select(
        F.sum(F.iff(pred & (F.col("IS_SNOW") == 1), 1, 0)).alias("TP"),
        F.sum(F.iff(pred & (F.col("IS_SNOW") == 0), 1, 0)).alias("FP"),
        F.sum(F.iff(~pred & (F.col("IS_SNOW") == 1), 1, 0)).alias("FN"),
        F.count("*").alias("N"),
    ).collect()[0]
    tp, fp, fn, n = (int(row["TP"] or 0), int(row["FP"] or 0), int(row["FN"] or 0), int(row["N"]))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"threshold_c": threshold, "tp": tp, "fp": fp, "fn": fn, "days": n,
            "precision": precision, "recall": recall, "f1": f1}


def snow_rule_eval(d: DataFrame) -> pd.DataFrame:
    train = materialize(d.filter(F.col("YEAR").isin(list(TRAIN_YEARS))), "TRAIN_DAYS")
    test = materialize(d.filter(F.col("YEAR") == TEST_YEAR), "TEST_DAYS")
    scored = [rule_counts(train, t) for t in THRESHOLDS]
    best = max(scored, key=lambda r: (round(r["f1"], 9), -r["threshold_c"]))
    rows = [dict(r, split="train 2012-2014") for r in scored]
    rows.append(dict(rule_counts(test, best["threshold_c"]), split=f"test {TEST_YEAR}"))
    return pd.DataFrame(rows)


def run(session: Session, out_dirs: list[pathlib.Path], csv_path: pathlib.Path = RAW_CSV) -> dict:
    raw = load_raw(session, csv_path)
    d = daily(raw)
    d = materialize(d, "DAILY_WEATHER")
    tables = {
        "MONTHLY_SUMMARY": monthly_summary(d),
        "WINTER_SUMMARY": winter_summary(d),
        "FREEZE_STREAKS": freeze_streaks(d),
        "SNOW_CHANCE": snow_chance(d),
    }
    frames = {}
    for name, df in tables.items():
        df.write.save_as_table(name, mode="overwrite")
        frames[name] = to_frame(session.table(name))
    frames["SNOW_RULE_EVAL"] = snow_rule_eval(d)
    frames["DAILY_WEATHER"] = to_frame(d)

    # Put the tables in a fixed order so the CSV files are the same on every run.
    order = {
        "MONTHLY_SUMMARY": ["LOCATION", "YEAR", "MONTH"],
        "WINTER_SUMMARY": ["LOCATION", "WINTER_START"],
        "FREEZE_STREAKS": ["DAYS", "LOCATION", "START_DAY"],
        "SNOW_CHANCE": ["TMAX_BAND", "IS_WET"],
        "DAILY_WEATHER": ["LOCATION", "DAY"],
    }
    for name, cols in order.items():
        asc = [False] + [True] * (len(cols) - 1) if name == "FREEZE_STREAKS" else True
        frames[name] = frames[name].sort_values(cols, ascending=asc).reset_index(drop=True)

    # Counts come back from SUM as floats; store them as whole numbers.
    for pdf in frames.values():
        for col in pdf.columns:
            if col in ("DAYS", "YEAR", "MONTH", "WINTER_START", "FULL_WINTER") or col.endswith("_DAYS") \
                    or col.startswith("IS_") or col in ("tp", "fp", "fn", "days"):
                if pdf[col].notna().all():
                    pdf[col] = pdf[col].astype(int)
                else:
                    pdf[col] = pdf[col].astype("Int64")

    summary = summarize(frames)
    for out in out_dirs:
        out.mkdir(parents=True, exist_ok=True)
        for name, pdf in frames.items():
            pdf.to_csv(out / f"{name.lower()}.csv", index=False, encoding="utf-8", float_format="%.4f",
                       lineterminator="\n")
        (out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def summarize(frames: dict) -> dict:
    w = frames["WINTER_SUMMARY"]
    s = frames["FREEZE_STREAKS"]
    ev = frames["SNOW_RULE_EVAL"]
    test = ev[ev["split"].str.startswith("test")].iloc[0]
    daily_df = frames["DAILY_WEATHER"]
    out = {
        "rows_loaded": int(len(daily_df)),
        "cities": sorted(daily_df["LOCATION"].unique().tolist()),
        "first_day": str(min(daily_df["DAY"])),
        "last_day": str(max(daily_df["DAY"])),
        "snow_days": {c: int(daily_df[daily_df.LOCATION == c]["IS_SNOW"].sum()) for c in sorted(daily_df.LOCATION.unique())},
        "frost_days": {c: int(daily_df[daily_df.LOCATION == c]["IS_FROST"].sum()) for c in sorted(daily_df.LOCATION.unique())},
        "snowiest_winter": {},
        "longest_freeze": {},
        "snow_rule": {
            "picked_threshold_c": float(test["threshold_c"]),
            "test_year": TEST_YEAR,
            "test_precision": round(float(test["precision"]), 3),
            "test_recall": round(float(test["recall"]), 3),
            "test_f1": round(float(test["f1"]), 3),
            "test_tp": int(test["tp"]), "test_fp": int(test["fp"]), "test_fn": int(test["fn"]),
        },
    }
    for c in out["cities"]:
        wc = w[(w.LOCATION == c) & (w.FULL_WINTER == 1)].sort_values(["SNOW_DAYS", "WINTER_START"], ascending=[False, True]).iloc[0]
        out["snowiest_winter"][c] = {"winter_start": int(wc.WINTER_START), "snow_days": int(wc.SNOW_DAYS)}
        sc = s[s.LOCATION == c]
        if len(sc):
            top = sc.iloc[0]
            out["longest_freeze"][c] = {"days": int(top.DAYS), "start": str(top.START_DAY), "end": str(top.END_DAY)}
    return out


def main() -> None:
    from snowday.session import get_session

    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--out", nargs="*", default=[str(ROOT / "data" / "out"), str(ROOT / "site" / "data")])
    args = p.parse_args()
    session = get_session()
    started = dt.datetime.now(dt.timezone.utc)
    summary = run(session, [pathlib.Path(o) for o in args.out])
    seconds = (dt.datetime.now(dt.timezone.utc) - started).total_seconds()
    import snowflake.snowpark

    run_info = {"date": started.date().isoformat(), "snowpark": snowflake.snowpark.__version__,
                "pandas": pd.__version__, "mode": "local testing", "seconds": round(seconds, 1)}
    for o in args.out:
        (pathlib.Path(o) / "run.json").write_text(json.dumps(run_info, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"pipeline finished in {seconds:.1f} s")


if __name__ == "__main__":
    main()
