"""Check expected quarterly archive coverage and ZIP integrity."""

from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DOWNLOAD_DIR = ROOT / "downloads"
START_YEAR, START_QUARTER = 2015, 1
END_YEAR, END_QUARTER = 2026, 3


def expected_periods():
    y, q = START_YEAR, START_QUARTER
    while (y, q) <= (END_YEAR, END_QUARTER):
        yield y, q
        if q == 4:
            y, q = y + 1, 1
        else:
            q += 1


def archive_period(path):
    match = re.search(r"(\d{4})[qQ]([1-4])", path.name, re.I)
    return (int(match.group(1)), int(match.group(2))) if match else None


def main():
    found = {}
    for path in DOWNLOAD_DIR.rglob("*.zip"):
        period = archive_period(path)
        if period and START_YEAR <= period[0] <= END_YEAR:
            if period in found:
                raise RuntimeError(f"Duplicate archive for {period}: {found[period]} and {path}")
            found[period] = path

    expected = list(expected_periods())
    missing = sorted(set(expected) - set(found))
    unexpected = sorted(set(found) - set(expected))

    print(f"Expected quarters: {len(expected)}")
    print(f"Found matching archives: {len(found)}")
    if missing:
        print("MISSING:")
        for p in missing:
            print(f"  {p[0]} Q{p[1]}")
    if unexpected:
        print("OUTSIDE TARGET RANGE:")
        for p in unexpected:
            print(f"  {p[0]} Q{p[1]}")

    bad = []
    for period, path in sorted(found.items()):
        try:
            with zipfile.ZipFile(path) as zf:
                bad_member = zf.testzip()
            if bad_member:
                bad.append((period, path, f"bad member: {bad_member}"))
            else:
                print(f"OK {period[0]} Q{period[1]}: {path.name}")
        except (OSError, zipfile.BadZipFile) as exc:
            bad.append((period, path, str(exc)))

    if bad:
        print("\nINVALID ARCHIVES:")
        for period, path, reason in bad:
            print(f"  {period}: {path} — {reason}")

    if missing or unexpected or bad or len(found) != len(expected):
        raise SystemExit("Archive check did not pass.")

    print("\nPASS: all expected archives are present and ZIP integrity checks passed.")


if __name__ == "__main__":
    main()
