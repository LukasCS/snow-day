"""Creates the Snowpark session.

By default the session runs in Snowpark's local testing mode
(Session.builder.config("local_testing", True)). That mode runs DataFrame
operations in this Python process with pandas, so it needs no Snowflake
account, no login and no network.

Set SNOWDAY_MODE=snowflake and the SNOWFLAKE_* variables below to run the same
code against a real Snowflake account. That path is written but has not been
run, because it needs an account.
"""
from __future__ import annotations

import os

from snowflake.snowpark import Session


def local_session() -> Session:
    return (
        Session.builder.config("local_testing", True)
        # Local testing mode sends usage telemetry to Snowflake unless told not to.
        .config("disable_local_testing_telemetry", True)
        .create()
    )


def snowflake_session() -> Session:  # pragma: no cover - needs a Snowflake account
    params = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "password": os.environ["SNOWFLAKE_PASSWORD"],
        "role": os.environ.get("SNOWFLAKE_ROLE", "SNOWDAY_ANALYST"),
        "warehouse": os.environ.get("SNOWFLAKE_WAREHOUSE", "SNOWDAY_WH"),
        "database": os.environ.get("SNOWFLAKE_DATABASE", "SNOWDAY"),
        "schema": os.environ.get("SNOWFLAKE_SCHEMA", "WEATHER"),
    }
    return Session.builder.configs(params).create()


def get_session() -> Session:
    if os.environ.get("SNOWDAY_MODE", "local") == "snowflake":  # pragma: no cover
        return snowflake_session()
    return local_session()
