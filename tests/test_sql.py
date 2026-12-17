"""The Snowflake SQL is written, not run (needs an account). These checks keep it in step with the pipeline."""
import re

from snowday import pipeline as P

from .conftest import ROOT

SQL = ROOT / "sql"


def test_every_city_table_has_the_row_access_policy():
    text = (SQL / "02_row_access.sql").read_text(encoding="utf-8")
    protected = set(re.findall(r"ALTER TABLE (\w+) ADD ROW ACCESS POLICY CITY_ROWS ON \(LOCATION\)", text))
    # Every pipeline table with a LOCATION column (SNOW_CHANCE pools both cities, so it has none).
    assert protected == {"DAILY_WEATHER", "MONTHLY_SUMMARY", "WINTER_SUMMARY", "FREEZE_STREAKS"}


def test_policy_argument_cannot_bind_to_the_mapping_table():
    text = (SQL / "02_row_access.sql").read_text(encoding="utf-8")
    assert "AS (CITY_VALUE STRING)" in text and "a.LOCATION = CITY_VALUE" in text


def test_raw_table_columns_match_the_csv():
    header = (ROOT / "data/raw/weather.csv").read_text(encoding="utf-8").splitlines()[0].upper().split(",")
    text = (SQL / "01_setup.sql").read_text(encoding="utf-8")
    body = text.split("CREATE OR REPLACE TABLE RAW_WEATHER (")[1].split(");")[0]
    cols = [line.strip().split()[0] for line in body.strip().splitlines()]
    assert cols == header


def test_pipeline_saves_the_tables_the_sql_names():
    src = (ROOT / "snowday/pipeline.py").read_text(encoding="utf-8")
    for t in ["RAW_WEATHER", "DAILY_WEATHER", "MONTHLY_SUMMARY", "WINTER_SUMMARY", "FREEZE_STREAKS", "SNOW_CHANCE"]:
        assert f'"{t}"' in src, t
    assert P.RAW_CSV.name == "weather.csv"
