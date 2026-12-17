# Data source

`raw/weather.csv`: daily weather for Seattle and New York, 2012-01-01 to 2015-12-31 (2,922 rows).

- Original data: NOAA Climate Data Online (U.S. Government work, public domain).
- File taken unchanged from the `vega-datasets` npm package, version 3.3.1, `data/weather.csv`.
  SHA-1 of the file: `33e7508566f8147b72480e4d9d123bf60dca9fab`.
- The package notes that the `weather` column (drizzle, fog, rain, snow, sun) was derived from several
  NOAA fields, and that the file is meant for teaching. Snow Day counts a day as a snow day when that
  column says `snow`.

Columns: location, date, precipitation (mm), temp_max (C), temp_min (C), wind (m/s), weather.
