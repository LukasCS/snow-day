import pathlib
import sys
import warnings

import pandas as pd
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

# Snowpark local testing prints a pandas reindex warning on filtered frames; it is not a test failure.
warnings.filterwarnings("ignore", message="Boolean Series key will be reindexed")

from snowday import pipeline as P  # noqa: E402
from snowday.session import local_session  # noqa: E402


@pytest.fixture(scope="session")
def session():
    s = local_session()
    yield s
    s.close()


@pytest.fixture(scope="session")
def daily_df(session):
    return P.materialize(P.daily(P.load_raw(session)), "DAILY_WEATHER")


@pytest.fixture(scope="session")
def raw_pd():
    p = pd.read_csv(ROOT / "data" / "raw" / "weather.csv", encoding="utf-8")
    p["date"] = pd.to_datetime(p["date"])
    p["year"] = p.date.dt.year
    p["month"] = p.date.dt.month
    return p
