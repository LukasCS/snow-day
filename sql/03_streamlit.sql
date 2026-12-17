-- Snow Day: the same Streamlit app inside Snowflake. Written, not run: needs a Snowflake account.
USE ROLE SYSADMIN;
USE SCHEMA SNOWDAY.WEATHER;

CREATE STAGE IF NOT EXISTS APP_STAGE;
-- PUT file://site/streamlit_app.py @APP_STAGE/snow_day AUTO_COMPRESS = FALSE OVERWRITE = TRUE;
-- The app reads site/data/*.csv; inside Snowflake those would be replaced by the tables above.

CREATE OR REPLACE STREAMLIT SNOW_DAY
  ROOT_LOCATION = '@SNOWDAY.WEATHER.APP_STAGE/snow_day'
  MAIN_FILE = 'streamlit_app.py'
  QUERY_WAREHOUSE = SNOWDAY_WH;
