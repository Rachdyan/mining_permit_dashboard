# Data Directory

This folder is used for local pipeline outputs such as:

- `momi.duckdb`
- GeoParquet exports
- temporary debugging artifacts

The database file is not committed to Git because it is too large for a normal GitHub repository and is generated data.

## Download A Prepared Database

If you want to run the dashboard without waiting for a fresh pipeline run, download the prepared DuckDB file from the placeholder link below and save it as:

`data/momi.duckdb`

Download link:

- `https://drive.google.com/file/d/10lYBleDGRE4qqe-k8_w9yiATuOmiOjEQ/view?usp=drive_link`

After downloading the file, place it inside this `data/` folder and then run the dashboard from the project root.
