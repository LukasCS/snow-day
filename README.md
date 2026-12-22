# Snow Day

Snow and frost in Seattle and New York, 2012 to 2015, from NOAA daily records. Every table is made
with **Snowpark for Python** DataFrames, and the results are shown in a **Streamlit** app that runs
in the browser tab with **stlite** (Streamlit in WebAssembly), so the page needs no server.

Live page (after the GitHub Pages deploy): https://lukascs.github.io/snow-day/

## Why it proves the skill

- **Snowpark DataFrames:** group-bys, window functions (`ROW_NUMBER` over a partition to find runs
  of frost days), `IFF`/`WHEN` flags, `DATE_PART`, `DATEADD`, saving tables, and a small
  train/test check, all in `snowday/pipeline.py`.
- **Tested without an account:** Snowpark's local testing mode
  (`Session.builder.config("local_testing", True)`) runs every transform in pytest. Each table is
  checked against the same numbers computed with plain pandas.
- **Found and pinned local testing bugs:** in Snowpark 1.60.0 local testing, an aggregate over a
  filtered DataFrame that was not saved gave NaN, and `to_pandas()` after a sort returned value
  columns out of order. The pipeline saves filtered rows first and reads rows with `collect()`;
  `tests/test_local_testing_quirk.py` keeps both cases as xfail tests.
- **Streamlit:** the app is tested headless with Streamlit's `AppTest`, and the same file runs in
  stlite on the static page.
- **Snowflake security, written:** a row access policy that limits each city role to its city's
  rows, in `sql/02_row_access.sql` (written, not run: needs a Snowflake account).

## Run it (one command)

```
python -m pip install -r requirements-dev.txt
python tools/see_it_run.py
```

`see_it_run.py` prints one line per check and exits 0 when all pass. It runs the tests, runs the
pipeline again and compares every output file with the ones the page ships, starts
`streamlit run` and waits for its health check, serves `site/` as static files, and re-measures the
numbers below.

Other commands:

| What | Command |
|---|---|
| Make the tables again (writes `site/data/`) | `python -m snowday.pipeline` |
| Open the app on this computer | `streamlit run site/streamlit_app.py` |
| Open the static page the way GitHub Pages serves it | `python -m http.server -d site 8000`, then http://localhost:8000 |
| Re-measure the README numbers | `python tools/prove.py --check` |
| Run against a real Snowflake account (not run yet) | set `SNOWDAY_MODE=snowflake` and the `SNOWFLAKE_*` variables in `snowday/session.py`, run `sql/01_setup.sql`, then `python -m snowday.pipeline` |

## Measured numbers

Measured with `python tools/prove.py` (Snowpark local testing mode, data below).

| Number | Value |
|---|---|
| Days loaded (2 cities, 2012-01-01 to 2015-12-31) | 2,922 |
| Snow days, New York / Seattle | 93 / 26 |
| Frost days (low at or below 0 C), New York / Seattle | 294 / 88 |
| Longest run of frost days, New York | 38 days (2015-01-25 to 2015-03-03) |
| Longest run of frost days, Seattle | 13 days (2013-01-10 to 2013-01-22) |
| Snow rule "something falls and the high is at or below T", T picked on 2012-2014 by F1 | 6 C |
| The rule on 2015 (a year it never saw): snow days found | 17 of 20 |
| The rule on 2015: false alarms | 11 |
| The rule on 2015: precision / recall | 0.61 / 0.85 |

Tests: `python -m pytest` gives 30 passed and 2 xfailed (the two pinned local testing bugs).

## What is in it

```
snowday/session.py         Snowpark session: local testing by default, real account behind SNOWDAY_MODE
snowday/pipeline.py        all transforms as Snowpark DataFrame operations
site/streamlit_app.py      the Streamlit app (same file for stlite, streamlit run and Streamlit in Snowflake)
site/index.html            static page that mounts the app with stlite 1.14.0
site/data/                 the tables the pipeline made, read by the app
sql/                       Snowflake setup, row access policy, Streamlit in Snowflake (written, not run)
tests/                     pytest: transforms vs pandas, quirks, AppTest, page and SQL checks
tools/see_it_run.py        one-command check
tools/prove.py             re-measures the numbers above
tools/take_shots.py        browser screenshots with Playwright (for a computer with a browser)
shots/                     pictures of the results (see "Not run yet")
```

## Data

NOAA Climate Data Online daily records for Seattle and New York (U.S. Government work, public
domain), taken unchanged from the `vega-datasets` npm package 3.3.1 (`data/weather.csv`). The
package says its `weather` column was derived from several NOAA fields for teaching; a snow day here
is a day that column marks `snow`. Details in `data/SOURCE.md`.

## Tested versions

| Tool | Version |
|---|---|
| Python | 3.13.18 (Linux) |
| snowflake-snowpark-python | 1.60.0 |
| pandas | 2.3.3 |
| streamlit | 1.68.0 (on the computer) |
| @stlite/browser | 1.14.0 (on the page; it ships its own Streamlit 1.65.0) |
| pytest | 9.2.0 |

All files are read and written as UTF-8, and the scripts call Python as `sys.executable`, so the
same commands work on Windows 11.

## Not run yet

- **Snowflake itself.** Every SQL file in `sql/` (warehouse, stage, `COPY INTO`, roles, the row
  access policy, Streamlit in Snowflake) is written, not run: needs a Snowflake account, and
  Snowflake accounts start as trials. Local testing mode runs DataFrame operations only.
- **The page in a real browser.** The build machine had no browser, and it could not reach
  jsDelivr, where stlite loads from. The app itself was run with `streamlit run` and with
  `AppTest`. To check the page: `python -m http.server -d site 8000` and open it, or run
  `python tools/take_shots.py` on a computer with Playwright.
- **Browser screenshots.** The pictures in `shots/` are drawn with matplotlib from the same tables
  the app shows, and each one says so. Replace them with `python tools/take_shots.py`.
- **CI and the Pages deploy** have not run (no repository yet).

## Screenshots

![Top](shots/browser-1-top.png)

![Will it snow](shots/browser-2-will-it-snow.png)

![Frost runs](shots/browser-3-frost-runs.png)
