  {
    slug: 'snow-day',
    row: 33,
    skill: 'Snowflake',
    name: 'Snow Day',
    tagline: 'Snow and frost in Seattle and New York from NOAA records, built with Snowpark and shown in a Streamlit app that runs in the browser.',
    summary: [
      'A Snowpark for Python pipeline turns 2,922 days of NOAA weather into monthly and winter summaries, runs of frost days (a ROW_NUMBER window) and a one-line snow rule picked on 2012-2014 and scored on 2015.',
      'Every transform runs in Snowpark\'s local testing mode and is checked against plain pandas, so no Snowflake account is used. The Streamlit app runs in the page with stlite; the Snowflake SQL (stages, roles, a row access policy per city) is written, not run.',
    ],
    kinds: ['data', 'app'],
    stack: ['Python', 'Snowpark', 'Streamlit', 'stlite', 'pytest'],
    live: { url: 'https://lukascs.github.io/snow-day/', label: 'Open the app', embed: true },
    checks: ['5 of 5 checks in one command: 30 of 30 tests (2 pinned local testing bugs as xfail), a fresh run gives the same 7 files, streamlit run answers its health check.', 'Snow rule on 2015, a year it never saw: 17 of 20 snow days, precision 0.61, recall 0.85. Snowflake account and real-browser test not run yet.'],
    shots: [
      { file: 'snow-day-1', alt: 'Bar chart of snow days per winter for New York and Seattle, with each city\'s longest run of frost days.' },
      { file: 'snow-day-2', alt: 'Precision, recall and F1 of the snow rule for each temperature, with the picked 6 C marked.' },
    ],
  },
