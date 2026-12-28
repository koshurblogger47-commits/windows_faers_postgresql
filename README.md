# Rebuilding a FAERS PostgreSQL Database on Windows

A reproducible, Windows-first workflow for downloading FDA FAERS Quarterly Data Extract (QDE) ASCII archives and importing them into PostgreSQL.

**Reference dataset covered by this release:** 2015 Q1 through 2026 Q3 (47 quarterly archives).

This repository contains code and instructions. It does **not** contain the FDA ZIP archives or a prebuilt database.

## What this project does

- Downloads quarterly FAERS ASCII ZIP archives from the FDA.
- Checks archive coverage and ZIP integrity.
- Creates seven relational data tables plus two import-management tables.
- Imports the seven ASCII data files in each archive using PostgreSQL bulk `COPY`.
- Stores the source year and quarter on every imported row.
- Stores deletion-list entries separately, preserving the deletion filename and quarter.
- Logs each successfully imported quarter and its row counts.
- Skips a quarter already present in the import log.

## Important interpretation notes

FAERS is a spontaneous-reporting system. Reports are not a representative sample of all treated patients. These data cannot, by themselves, establish incidence, prove causation, or estimate a patient's probability of an outcome. A report may contain multiple drugs, reactions, and outcomes.

FAERS is case/version based:
- `CASEID` identifies a case.
- `PRIMARYID` identifies an individual report/version.
- Do not assume that repeated `CASEID` values are duplicate rows.
- Preserve report versions and document any later version-selection rule used for an analysis.

Deletion files are loaded into `faers_deleted_reports`; the importer does **not** delete matching records from the seven main tables. Deletion-file semantics and the appropriate analysis-time handling should be reviewed and documented before filtering data.

The quarterly FDA extracts are not cumulative. Each archive represents its stated quarter's extract. See the FDA documentation linked below.

## Repository layout

```text
faers-windows-postgresql/
├── README.md
├── requirements.txt
├── .gitignore
├── sql/
│   └── create_schema.sql
└── scripts/
    ├── download_faers.py
    ├── check_archives.py
    ├── import_faers.py
    └── verify_database.py
```

## 1. Install PostgreSQL on Windows

1. Download the Windows installer from the [official PostgreSQL download page](https://www.postgresql.org/download/windows/).
2. Install PostgreSQL 16.x (the workflow was developed against PostgreSQL server 16.1; other supported versions may work, but have not been validated here).
3. During setup, remember the password you create for the `postgres` database superuser.
4. Keep the PostgreSQL command-line tools selected in the installer.
5. Open **Anaconda Prompt** or **Command Prompt** and test:

```cmd
psql --version
```

If Windows says `psql` is not recognized, add the PostgreSQL `bin` directory to your PATH. It is commonly located at:

```text
C:\Program Files\PostgreSQL\16\bin
```

Close and reopen the prompt after changing PATH.

PostgreSQL's official Windows installation instructions:  
https://www.postgresql.org/download/windows/

## 2. Install Python

Use Python 3.12. Either install it from [python.org](https://www.python.org/downloads/windows/) or use Anaconda.

### Anaconda option

Open Anaconda Prompt:

```cmd
conda create -n faers python=3.12 -y
conda activate faers
```

## 3. Download this repository

Install Git for Windows if needed: https://git-scm.com/download/win

In Anaconda Prompt:

```cmd
cd %USERPROFILE%
git clone https://github.com/YOUR-GITHUB-USERNAME/faers-windows-postgresql.git
cd faers-windows-postgresql
```

Replace `YOUR-GITHUB-USERNAME` with the account that hosts this repository.

If you downloaded the repository as a ZIP instead, extract it and `cd` into the extracted folder.

## 4. Install Python dependencies

With the `faers` environment activated and the prompt in the repository folder:

```cmd
python -m pip install --upgrade pip
pip install -r requirements.txt
```

## 5. Create the database

First create an empty database:

```cmd
psql -U postgres -c "CREATE DATABASE faers;"
```

Enter the PostgreSQL password when prompted.

Then create the tables:

```cmd
psql -U postgres -d faers -f sql\create_schema.sql
```

The schema contains these nine tables:

| Table | Purpose |
|---|---|
| `demo` | Demographic and case-level report data |
| `drug` | Drugs reported in a case |
| `indi` | Indications |
| `outc` | Outcomes |
| `reac` | Adverse reactions |
| `rpsr` | Report sources |
| `ther` | Drug therapy dates and duration |
| `faers_deleted_reports` | Deletion-list entries, retained separately |
| `faers_imported_quarters` | Successfully imported quarter log and row counts |

All source fields are stored as `VARCHAR` to preserve the original text representation. The two provenance fields, `source_year` and `source_quarter`, identify the source archive for every row in the seven data tables.

If you already created the database and these tables, **do not drop them**. The schema uses `CREATE TABLE IF NOT EXISTS`; it will not replace existing tables. For an existing database, check that its columns match the schema before importing.

## 6. Download FDA quarterly archives

The downloader targets 2015 Q1 through 2026 Q3 by default. It saves archives under:

```text
downloads\2015\
downloads\2016\
...
downloads\2026\
```

Run:

```cmd
python scripts\download_faers.py
```

The script tries the FDA archive filename's lowercase and uppercase `q` variants, validates each downloaded ZIP, and leaves a valid existing archive in place.

**Updating the time range:** Edit `START_YEAR`, `START_QUARTER`, `END_YEAR`, and `END_QUARTER` near the top of `scripts\download_faers.py`. Check the FDA quarterly-data page first to confirm that the quarter has been released and the archive is available.

Official FDA quarterly data page:  
https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html

FDA overview and notes on quarterly files:  
https://www.fda.gov/drugs/fda-adverse-event-monitoring-system-aems/fda-adverse-event-monitoring-system-aems-latest-quarterly-data-files

## 7. Check archive coverage and integrity

Run:

```cmd
python scripts\check_archives.py
```

For the reference range, the script should find 47 archives with no missing quarters and verify ZIP integrity. This check does not validate every row's clinical meaning; the importer also validates the seven data-file headers and row field counts.

## 8. Import the archives

Make sure:
- PostgreSQL is running.
- The database `faers` exists.
- The nine tables have been created.
- The ZIP archives are in the `downloads` directory.
- The `faers` Python environment is active.

Run:

```cmd
python scripts\import_faers.py
```

The script prompts for the PostgreSQL password; it does not store credentials in the repository.

Each quarter is processed in a database transaction. If any required data file fails validation or import, that quarter is rolled back. Successfully imported quarters are recorded in `faers_imported_quarters`. Running the importer again skips quarters already logged.

The importer uses ZIP member names rather than assuming a fixed order of files inside each archive. It streams records in batches rather than loading an entire quarterly file into memory.

## 9. Verify the database

Run:

```cmd
python scripts\verify_database.py
```

Or use `psql`:

```cmd
psql -U postgres -d faers -c "SELECT COUNT(*) AS imported_quarters, MIN(import_year) AS first_year, MAX(import_year) AS latest_year FROM faers_imported_quarters;"
```

For the reference release, expect 47 imported quarters, from 2015 through 2026.

To view row counts recorded at import time:

```cmd
psql -U postgres -d faers -c "SELECT import_year, import_quarter, demo_rows, drug_rows, indi_rows, outc_rows, reac_rows, rpsr_rows, ther_rows FROM faers_imported_quarters ORDER BY import_year, import_quarter;"
```

The verification script uses PostgreSQL's table statistics for estimated current row counts. These are estimates, not exact `COUNT(*)` results. Exact counts over hundreds of millions of rows can take a long time.

## 10. Re-running and extending the database

- Re-running the importer is safe for quarters already recorded in `faers_imported_quarters`; they are skipped.
- If a quarter fails, its transaction is rolled back and it is not added to the import log. Correct the cause and rerun.
- Do not manually delete an import-log row unless you have confirmed that the corresponding quarter's data should be re-imported. The importer does not automatically remove old rows before retrying.
- To extend the dataset, update the date range in the downloader and confirm new quarter archive naming and schemas on the FDA site before importing.
- Keep a record of the date you downloaded the FDA archives. FDA may update or replace quarterly extracts.

## 11. Data model

The seven FAERS data tables use the FDA ASCII file headers:

- `DEMO`
- `DRUG`
- `INDI`
- `OUTC`
- `REAC`
- `RPSR`
- `THER`

The tables are linked by `PRIMARYID` and/or `CASEID` as supplied by the FDA. The importer does not impose artificial uniqueness on report rows.

The deletion table has a composite primary key of `(caseid, deletion_year, deletion_quarter, source_file)` so that source provenance is retained when an ID appears in more than one deletion file.

The import log has a composite primary key of `(import_year, import_quarter)`.

## 12. Troubleshooting

### `psql` is not recognized

Add the PostgreSQL `bin` directory to Windows PATH, then close and reopen Anaconda Prompt.

### `ModuleNotFoundError: No module named 'psycopg2'`

Activate the environment and reinstall dependencies:

```cmd
conda activate faers
pip install -r requirements.txt
```

### PostgreSQL password authentication failed

Confirm the password for the PostgreSQL user specified in `scripts\import_faers.py`. The default user is `postgres`. Do not put passwords in source code or commit them to GitHub.

### Missing archive or download returns 404

Check the FDA quarterly-data page. The quarter may not yet be published, or the archive name may have changed. Do not rename an unrelated ZIP to make it match.

### Header mismatch

Stop and inspect the FDA archive's README and file headers. Do not bypass header validation. FDA may change the schema over time.

### Import is slow

The archives contain large files. PostgreSQL bulk `COPY` is used to improve loading speed. Keep sufficient free disk space for both the ZIP files and PostgreSQL data directory. Avoid running full-table exact counts during import.

## Sources and acknowledgments

- U.S. Food and Drug Administration, [AEMS Quarterly Data Extract Files](https://fis.fda.gov/extensions/FPD-QDE-FAERS/FPD-QDE-FAERS.html).
- U.S. Food and Drug Administration, [Latest Quarterly Data Files and FAERS overview](https://www.fda.gov/drugs/fda-adverse-event-monitoring-system-aems/fda-adverse-event-monitoring-system-aems-latest-quarterly-data-files).
- U.S. Food and Drug Administration, [FAERS Quarterly Data Files Documentation](https://www.fda.gov/drugs/fda-adverse-event-monitoring-system-aems/faers-quarterly-data-files-documentation).

FAERS data are provided by FDA. This repository is an independent community/research workflow and is not affiliated with or endorsed by FDA.

## License

The code in this repository is released under the MIT License. FDA data remain subject to the terms and notices provided by FDA; this repository does not relicense the underlying data.
