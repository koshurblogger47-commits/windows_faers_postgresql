"""Report import coverage, logged row counts, deletion entries, and estimated table sizes."""

import getpass
import psycopg2

DB_NAME = "faers"
DB_USER = "postgres"
DB_HOST = "localhost"
DB_PORT = 5432

TABLES = ["demo", "drug", "indi", "outc", "reac", "rpsr", "ther"]


def main():
    password = getpass.getpass(f"PostgreSQL password for {DB_USER}: ")
    conn = psycopg2.connect(
        dbname=DB_NAME, user=DB_USER, password=password,
        host=DB_HOST, port=DB_PORT
    )
    try:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT COUNT(*), MIN(import_year), MIN(import_quarter)
                    FILTER (WHERE import_year = 2015),
                       MAX(import_year), MAX(import_quarter)
                    FILTER (WHERE import_year = 2026)
                FROM faers_imported_quarters
            """)
            print("\nQUARTER COVERAGE")
            print("count, first_year, first_quarter, latest_year, latest_quarter")
            print(cur.fetchone())

            cur.execute("""
                SELECT COALESCE(SUM(demo_rows), 0),
                       COALESCE(SUM(drug_rows), 0),
                       COALESCE(SUM(indi_rows), 0),
                       COALESCE(SUM(outc_rows), 0),
                       COALESCE(SUM(reac_rows), 0),
                       COALESCE(SUM(rpsr_rows), 0),
                       COALESCE(SUM(ther_rows), 0)
                FROM faers_imported_quarters
            """)
            print("\nROW COUNTS RECORDED DURING IMPORT")
            for table, count in zip(TABLES, cur.fetchone()):
                print(f"{table:8s} {count:>15,}")

            cur.execute("""
                SELECT COUNT(*), COUNT(DISTINCT caseid), COUNT(DISTINCT source_file)
                FROM faers_deleted_reports
            """)
            print("\nDELETION-LIST ENTRIES")
            print("entries, distinct_caseids, distinct_source_files")
            print(cur.fetchone())

            cur.execute("""
                SELECT relname, n_live_tup
                FROM pg_stat_user_tables
                WHERE schemaname = 'public'
                  AND relname = ANY(%s)
                ORDER BY relname
            """, (TABLES,))
            print("\nESTIMATED CURRENT TABLE ROW COUNTS (not exact COUNT(*))")
            for table, estimate in cur.fetchall():
                print(f"{table:8s} {estimate:>15,}")

    finally:
        conn.close()


if __name__ == "__main__":
    main()
