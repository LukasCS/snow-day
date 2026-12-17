# Snowflake SQL (written, not run: needs a Snowflake account)

Snowflake accounts start as trials, and this project uses no trial or login, so nothing in this
folder has been run against Snowflake. `tests/test_sql.py` only checks that the files cover every
table the pipeline makes and that each table with a LOCATION column gets the row access policy.

| File | What it does |
|---|---|
| `01_setup.sql` | Warehouse, database, schema, file format, stage, raw table and `COPY INTO` for `data/raw/weather.csv`. |
| `02_row_access.sql` | Roles per city, a mapping table and a row access policy so each role sees only its city's rows. |
| `03_streamlit.sql` | Puts `site/streamlit_app.py` into Streamlit in Snowflake. |

Things local testing cannot do, and why they are here: row access policies, roles and grants,
warehouses, stages and `COPY INTO`, and Streamlit in Snowflake all live in the Snowflake service.
Snowpark's local testing mode runs DataFrame operations only.
