Snow Day - snow and frost statistics for two cities with Snowpark, shown in a Streamlit app that runs in the browser | Python, Snowpark, Streamlit, stlite, pytest

- Built a Snowpark for Python pipeline over 2,922 days of NOAA records (group-bys, a ROW_NUMBER window to find runs of frost days, date functions) and tested every transform in Snowpark's local testing mode against plain pandas (30 of 30 pytest tests pass).
- Found two Snowpark 1.60.0 local testing bugs (an aggregate over an unsaved filter gave NaN; to_pandas() after a sort misaligned columns), worked around both and pinned them as xfail tests.
- Picked a one-line snow rule on 2012-2014 data and scored it on 2015, which it never saw: 17 of 20 snow days found, precision 0.61, recall 0.85; shipped the Streamlit app as a static GitHub Pages page with stlite and wrote a Snowflake row access policy per city role.

Skills: Snowflake Snowpark (Python DataFrame API, local testing mode), Snowflake SQL (stages, COPY INTO, roles, row access policies, Streamlit in Snowflake; written, not run), Streamlit, stlite and Pyodide, pandas, pytest, Streamlit AppTest, data pipelines, GitHub Actions, GitHub Pages
