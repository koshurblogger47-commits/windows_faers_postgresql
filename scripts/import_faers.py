"""Stream FDA FAERS ASCII quarterly archives into PostgreSQL."""

import csv
import getpass
import io
import re
import zipfile
from pathlib import Path, PurePosixPath

import psycopg2

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_DIR = ROOT / "downloads"

DB_NAME = "faers"
DB_USER = "postgres"
DB_HOST = "localhost"
DB_PORT = 5432
BATCH_SIZE = 20000

START_YEAR, START_QUARTER = 2015, 1
END_YEAR, END_QUARTER = 2026, 3

EXPECTED_COLUMNS = {
    "demo": ["primaryid", "caseid", "caseversion", "i_f_code", "event_dt", "mfr_dt",
             "init_fda_dt", "fda_dt", "rept_cod", "auth_num", "mfr_num", "mfr_sndr",
             "lit_ref", "age", "age_cod", "age_grp", "sex", "e_sub", "wt", "wt_cod",
             "rept_dt", "to_mfr", "occp_cod", "reporter_country", "occr_country"],
    "drug": ["primaryid", "caseid", "drug_seq", "role_cod", "drugname", "prod_ai",
             "val_vbm", "route", "dose_vbm", "cum_dose_chr", "cum_dose_unit", "dechal",
             "rechal", "lot_num", "exp_dt", "nda_num", "dose_amt", "dose_unit",
             "dose_form", "dose_freq"],
    "indi": ["primaryid", "caseid", "indi_drug_seq", "indi_pt"],
    "outc": ["primaryid", "caseid", "outc_cod"],
    "reac": ["primaryid", "caseid", "pt", "drug_rec_act"],
    "rpsr": ["primaryid", "caseid", "rpsr_cod"],
    "ther": ["primaryid", "caseid", "dsg_drug_seq", "start_dt", "end_dt", "dur", "dur_cod"],
}
TABLES = list(EXPECTED_COLUMNS)


def expected_periods():
    y, q = START_YEAR, START_QUARTER
    while (y, q) <= (END_YEAR, END_QUARTER):
        yield y, q
        if q == 4:
            y, q = y + 1, 1
        else:
            q += 1


def discover_archives():
    archives = {}
    for path in DOWNLOAD_DIR.rglob("*.zip"):
        match = re.search(r"(\d{4})[qQ]([1-4])", path.name, re.I)
        if not match:
            continue
        period = int(match.group(1)), int(match.group(2))
        if period < (START_YEAR, START_QUARTER) or period > (END_YEAR, END_QUARTER):
            continue
        if period in archives:
            raise RuntimeError(f"Duplicate archive for {period}: {archives[period]} and {path}")
        archives[period] = path

    missing = sorted(set(expected_periods()) - set(archives))
    if missing:
        raise RuntimeError(f"Missing archives: {missing}")
    return archives


def find_archive_members(zf):
    members = zf.namelist()
    data_files = {}
    for table in TABLES:
        matches = [
            name for name in members
            if PurePosixPath(name).name.upper().startswith(table.upper())
            and PurePosixPath(name).suffix.upper() == ".TXT"
            and "DELETE" not in PurePosixPath(name).name.upper()
        ]
        if len(matches) != 1:
            raise RuntimeError(f"Expected exactly one {table.upper()} TXT file; found: {matches}")
        data_files[table] = matches[0]

    deletion_files = [
        name for name in members
        if "DELETE" in PurePosixPath(name).name.upper()
        and PurePosixPath(name).suffix.upper() == ".TXT"
    ]
    return data_files, deletion_files


def copy_rows(cursor, table, zf, member, year, quarter):
    expected = EXPECTED_COLUMNS[table]
    target_columns = expected + ["source_year", "source_quarter"]
    copy_sql = (
        f"COPY {table} ({', '.join(target_columns)}) "
        "FROM STDIN WITH (FORMAT CSV, DELIMITER ',', QUOTE '\"', ESCAPE '\"', NULL '')"
    )
    total = 0
    batch = []

    with zf.open(member) as raw:
        with io.TextIOWrapper(raw, encoding="latin-1", newline="") as source:
            reader = csv.reader(source, delimiter="$", quotechar='"')
            header = next(reader, None)
            if header is None:
                raise RuntimeError(f"Empty data file: {member}")

            actual = [value.strip().lstrip("\ufeff").lower() for value in header]
            if actual != expected:
                raise RuntimeError(
                    f"Header mismatch in {member}\nExpected: {expected}\nActual: {actual}"
                )

            for line_number, row in enumerate(reader, start=2):
                if not row:
                    continue
                if len(row) != len(expected):
                    raise RuntimeError(
                        f"Field-count mismatch in {member}, line {line_number}: "
                        f"expected {len(expected)}, got {len(row)}"
                    )
                row.extend((str(year), str(quarter)))
                batch.append(row)

                if len(batch) >= BATCH_SIZE:
                    total += flush_batch(cursor, copy_sql, batch)
                    batch.clear()

            if batch:
                total += flush_batch(cursor, copy_sql, batch)

    return total


def flush_batch(cursor, copy_sql, batch):
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerows(batch)
    buffer.seek(0)
    cursor.copy_expert(copy_sql, buffer)
    return len(batch)


def copy_deletion_files(cursor, zf, members, year, quarter):
    if not members:
        return

    cursor.execute("""
        CREATE TEMP TABLE faers_deleted_stage (
            caseid VARCHAR
        ) ON COMMIT DROP
    """)
    stage_copy = """
        COPY faers_deleted_stage (caseid)
        FROM STDIN WITH (FORMAT CSV, DELIMITER ',', QUOTE '"', NULL '')
    """

    for member in members:
        cursor.execute("TRUNCATE faers_deleted_stage")
        batch = []
        total = 0

        with zf.open(member) as raw:
            with io.TextIOWrapper(raw, encoding="latin-1", newline="") as source:
                for line in source:
                    caseid = line.strip()
                    if not caseid:
                        continue
                    batch.append([caseid])
                    if len(batch) >= BATCH_SIZE:
                        total += flush_batch(cursor, stage_copy, batch)
                        batch.clear()

                if batch:
                    total += flush_batch(cursor, stage_copy, batch)

        source_file = PurePosixPath(member).name
        cursor.execute("""
            INSERT INTO faers_deleted_reports
                (caseid, deletion_year, deletion_quarter, source_file)
            SELECT DISTINCT caseid, %s, %s, %s
            FROM faers_deleted_stage
            WHERE caseid IS NOT NULL
            ON CONFLICT DO NOTHING
        """, (year, quarter, source_file))

        print(f"    {source_file}: {total:,} source entries")


def import_quarter(conn, year, quarter, archive_path):
    cur = conn.cursor()
    try:
        cur.execute("""
            SELECT 1 FROM faers_imported_quarters
            WHERE import_year = %s AND import_quarter = %s
        """, (year, quarter))
        if cur.fetchone():
            conn.rollback()
            print(f"SKIP {year} Q{quarter}: already in import log")
            return

        print(f"\nIMPORT {year} Q{quarter}: {archive_path.name}")
        counts = {}

        with zipfile.ZipFile(archive_path) as zf:
            bad_member = zf.testzip()
            if bad_member:
                raise RuntimeError(f"Corrupt ZIP member: {bad_member}")

            data_files, deletion_files = find_archive_members(zf)

            for table in TABLES:
                print(f"  Loading {table}...")
                counts[table] = copy_rows(
                    cur, table, zf, data_files[table], year, quarter
                )
                print(f"    {counts[table]:,} rows")

            print("  Loading deletion-list entries separately...")
            copy_deletion_files(cur, zf, deletion_files, year, quarter)

        cur.execute("""
            INSERT INTO faers_imported_quarters (
                import_year, import_quarter, archive_name,
                demo_rows, drug_rows, indi_rows, outc_rows,
                reac_rows, rpsr_rows, ther_rows
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            year, quarter, archive_path.name,
            counts["demo"], counts["drug"], counts["indi"], counts["outc"],
            counts["reac"], counts["rpsr"], counts["ther"]
        ))

        conn.commit()
        print(f"COMMITTED {year} Q{quarter}")

    except Exception:
        conn.rollback()
        print(f"ROLLED BACK {year} Q{quarter}; see error below.")
        raise
    finally:
        cur.close()


def main():
    archives = discover_archives()
    print(f"Found {len(archives)} archives for 2015 Q1–2026 Q3.")

    password = getpass.getpass(f"PostgreSQL password for {DB_USER}: ")
    conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=password,
        host=DB_HOST, port=DB_PORT
    )
    try:
        for (year, quarter), path in sorted(archives.items()):
            import_quarter(conn, year, quarter, path)
    finally:
        conn.close()

    print("\nImport run finished.")


if __name__ == "__main__":
    main()
