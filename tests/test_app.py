"""Runs the Streamlit app headless with Streamlit's own AppTest and checks what it shows."""
import json

from streamlit.testing.v1 import AppTest

from .conftest import ROOT

APP = str(ROOT / "site" / "streamlit_app.py")


def run_app():
    at = AppTest.from_file(APP, default_timeout=60)
    at.run()
    assert not at.exception, at.exception
    return at


def test_app_shows_the_pipeline_numbers():
    summary = json.loads((ROOT / "site/data/summary.json").read_text(encoding="utf-8"))
    at = run_app()
    assert at.title[0].value == "Snow Day"
    metrics = {m.label + "|" + str(i): m.value for i, m in enumerate(at.metric)}
    values = list(metrics.values())
    assert str(summary["snow_days"]["New York"]) in values
    assert str(summary["snow_days"]["Seattle"]) in values
    assert f"{summary['longest_freeze']['New York']['days']} days" in values


def test_snow_chance_answers_from_the_table():
    at = run_app()
    at.slider[0].set_value(1.0).run()
    at.radio[0].set_value("Yes").run()
    chance = [m for m in at.metric if m.label == "Snow on days like this"][0]
    assert chance.value == "100 %"  # 11 of 11 wet days with a high above 0 to 2 C were snow days
    at.slider[0].set_value(15.0).run()
    at.radio[0].set_value("No").run()
    chance = [m for m in at.metric if m.label == "Snow on days like this"][0]
    assert chance.value == "0 %"


def test_one_city_only():
    at = run_app()
    at.multiselect[0].set_value(["Seattle"]).run()
    assert not at.exception
    assert [h.value for h in at.subheader][0] == "Seattle"
