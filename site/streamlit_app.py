"""Snow Day: the Streamlit app.

The same file runs three ways:
  - in the browser tab with stlite (site/index.html mounts it, Python runs in WebAssembly);
  - on a computer with `streamlit run site/streamlit_app.py`;
  - in Streamlit in Snowflake, where it would read the tables from a Snowpark session
    (written, not run: needs a Snowflake account).

The tables in data/ were made by the Snowpark pipeline (snowday/pipeline.py) in local testing mode.
"""
import json
import pathlib

import pandas as pd
import streamlit as st

HERE = pathlib.Path(__file__).resolve().parent
DATA = HERE / "data"
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


@st.cache_data
def load():
    def read(name):
        return pd.read_csv(DATA / f"{name}.csv", encoding="utf-8")

    tables = {n: read(n) for n in ["monthly_summary", "winter_summary", "freeze_streaks", "snow_chance",
                                   "snow_rule_eval", "daily_weather"]}
    summary = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))
    run = json.loads((DATA / "run.json").read_text(encoding="utf-8")) if (DATA / "run.json").exists() else {}
    return tables, summary, run


def band_for(tmax):
    edges = [(0, "1: 0 or below"), (2, "2: above 0 to 2"), (4, "3: above 2 to 4"), (6, "4: above 4 to 6"),
             (10, "5: above 6 to 10")]
    for hi, label in edges:
        if tmax <= hi:
            return label
    return "6: above 10"


st.set_page_config(page_title="Snow Day", layout="wide")
t, summary, run = load()

st.title("Snow Day")
st.write(
    "Snow and frost in Seattle and New York, 2012 to 2015, from NOAA daily records. "
    "Every table on this page was made with Snowpark DataFrames, run in Snowpark's local testing mode."
)
if run:
    st.caption(f"Tables made on {run.get('date', '?')} with snowflake-snowpark-python {run.get('snowpark', '?')}.")

cities = st.multiselect("Cities", summary["cities"], default=summary["cities"])
if not cities:
    st.info("Pick at least one city.")
    st.stop()

cols = st.columns(len(cities))
for col, city in zip(cols, cities):
    lf = summary["longest_freeze"].get(city, {})
    with col:
        st.subheader(city)
        st.metric("Snow days in 4 years", summary["snow_days"][city])
        st.metric("Frost days (low at or below 0 C)", summary["frost_days"][city])
        if lf:
            st.metric("Longest run of frost days", f"{lf['days']} days", help=f"{lf['start']} to {lf['end']}")

st.header("Snow days per winter")
w = t["winter_summary"]
w = w[w.LOCATION.isin(cities) & (w.FULL_WINTER == 1)].copy()
w["Winter"] = w.WINTER_START.astype(str) + "-" + (w.WINTER_START + 1).astype(str).str[-2:]
st.bar_chart(w.pivot(index="Winter", columns="LOCATION", values="SNOW_DAYS"))
st.caption("December to February. Only the three complete winters are shown (the data starts in January 2012).")

st.header("Snow days by month")
m = t["monthly_summary"]
m = m[m.LOCATION.isin(cities)]
grid = m.pivot_table(index=["LOCATION", "YEAR"], columns="MONTH", values="SNOW_DAYS", aggfunc="sum").fillna(0)
grid.columns = [MONTHS[int(c) - 1] for c in grid.columns]
st.dataframe(grid.astype(int), use_container_width=True)

st.header("Will it snow?")
st.write("Pick a daily high and whether anything falls. The answer is the share of such days in "
         "2012 to 2014 that were snow days (both cities together).")
c1, c2 = st.columns(2)
with c1:
    tmax = st.slider("Daily high (C)", min_value=-8.0, max_value=20.0, value=3.0, step=0.5)
with c2:
    wet = st.radio("Rain or snow falls that day?", ["Yes", "No"], horizontal=True)
sc = t["snow_chance"]
row = sc[(sc.TMAX_BAND == band_for(tmax)) & (sc.IS_WET == (1 if wet == "Yes" else 0))]
if len(row):
    r = row.iloc[0]
    st.metric("Snow on days like this", f"{r.SNOW_SHARE * 100:.0f} %",
              help=f"{int(r.SNOW_DAYS)} of {int(r.DAYS)} days in band {r.TMAX_BAND[3:]} C")
    st.caption(f"Based on {int(r.DAYS)} days with a high {r.TMAX_BAND[3:]} C.")

rule = summary["snow_rule"]
st.subheader("A one-line snow rule, checked on a year it never saw")
st.write(
    f"Rule: snow day if something falls and the high is at or below **{rule['picked_threshold_c']:g} C**. "
    f"The {rule['picked_threshold_c']:g} C was picked on 2012-2014. On {rule['test_year']} it found "
    f"{rule['test_tp']} of {rule['test_tp'] + rule['test_fn']} snow days (recall {rule['test_recall']:.2f}) "
    f"with {rule['test_fp']} false alarms (precision {rule['test_precision']:.2f})."
)
ev = t["snow_rule_eval"]
st.line_chart(ev[ev.split.str.startswith("train")].set_index("threshold_c")[["precision", "recall", "f1"]])

st.header("Longest runs of frost days")
fs = t["freeze_streaks"]
st.dataframe(fs[fs.LOCATION.isin(cities)].head(10).reset_index(drop=True), use_container_width=True)

with st.expander("One day at a time"):
    d = t["daily_weather"]
    city = st.selectbox("City", cities)
    month = st.selectbox("Month", sorted(d.DAY.str[:7].unique()), index=12)
    st.dataframe(d[(d.LOCATION == city) & (d.DAY.str[:7] == month)][
        ["DAY", "WEATHER", "TMAX_C", "TMIN_C", "PRECIP_MM", "IS_SNOW", "IS_FROST"]].reset_index(drop=True),
        use_container_width=True)

st.caption("Data: NOAA Climate Data Online (public domain), as packaged in vega-datasets 3.3.1. "
           "Source code: github.com/LukasCS/snow-day")
