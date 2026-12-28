"""Download FDA FAERS ASCII quarterly ZIP archives for Windows."""

from pathlib import Path
import argparse
import requests
import zipfile

START_YEAR = 2015
START_QUARTER = 1
END_YEAR = 2026
END_QUARTER = 3

BASE_URL = "https://fis.fda.gov/content/Exports"
ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_DIR = ROOT / "downloads"
TIMEOUT = 90
CHUNK_SIZE = 1024 * 1024


def periods():
    year, quarter = START_YEAR, START_QUARTER
    while (year, quarter) <= (END_YEAR, END_QUARTER):
        yield year, quarter
        if quarter == 4:
            year += 1
            quarter = 1
        else:
            quarter += 1


def valid_zip(path: Path) -> bool:
    try:
        with zipfile.ZipFile(path) as zf:
            return zf.testzip() is None
    except (OSError, zipfile.BadZipFile):
        return False


def candidate_urls(year: int, quarter: int):
    # FDA archive filenames have used both lowercase and uppercase Q.
    stem = f"faers_ascii_{year}"
    for q in (f"q{quarter}", f"Q{quarter}"):
        yield f"{BASE_URL}/{stem}{q}.zip"


def download_one(session, year: int, quarter: int, overwrite: bool):
    folder = DOWNLOAD_DIR / str(year)
    folder.mkdir(parents=True, exist_ok=True)
    destination = folder / f"faers_ascii_{year}q{quarter}.zip"

    if destination.exists() and not overwrite and valid_zip(destination):
        print(f"SKIP existing valid archive: {destination.name}")
        return True

    errors = []
    for url in candidate_urls(year, quarter):
        temp_path = destination.with_suffix(".zip.part")
        try:
            print(f"Trying {url}")
            with session.get(url, stream=True, timeout=TIMEOUT) as response:
                if response.status_code == 404:
                    errors.append(f"404: {url}")
                    continue
                response.raise_for_status()

                with open(temp_path, "wb") as output:
                    for chunk in response.iter_content(chunk_size=CHUNK_SIZE):
                        if chunk:
                            output.write(chunk)

            if not valid_zip(temp_path):
                temp_path.unlink(missing_ok=True)
                errors.append(f"Downloaded file was not a valid ZIP: {url}")
                continue

            temp_path.replace(destination)
            print(f"DOWNLOADED: {destination}")
            return True

        except requests.RequestException as exc:
            temp_path.unlink(missing_ok=True)
            errors.append(f"{url}: {exc}")

    print(f"FAILED {year} Q{quarter}:")
    for error in errors:
        print(f"  {error}")
    return False


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--overwrite", action="store_true",
        help="Redownload archives even if a valid local ZIP already exists."
    )
    args = parser.parse_args()

    session = requests.Session()
    session.headers.update({"User-Agent": "FAERS-Windows-PostgreSQL-research-workflow/1.0"})

    failed = []
    all_periods = list(periods())
    print(f"Targeting {len(all_periods)} quarters.")

    for year, quarter in all_periods:
        if not download_one(session, year, quarter, args.overwrite):
            failed.append((year, quarter))

    print("\nDOWNLOAD SUMMARY")
    print(f"Requested quarters: {len(all_periods)}")
    print(f"Failed quarters: {len(failed)}")
    if failed:
        print("Check FDA availability and retry these quarters:")
        for year, quarter in failed:
            print(f"  {year} Q{quarter}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
