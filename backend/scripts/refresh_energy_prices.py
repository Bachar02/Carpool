"""Refresh backend/data/lookups/energy-prices.json from the official price sources.

Offline maintenance only: the application never runs this and never downloads prices
itself. Usage and review steps are in docs/data/lookup-snapshots.md ("Rebuild").

Two ways to run it, from the repository root:

    python -I backend/scripts/refresh_energy_prices.py --download-dir <new empty dir>
    python -I backend/scripts/refresh_energy_prices.py --from-dir <dir> --retrieved-at <time>

The first downloads the three sources into a directory that must not exist yet or be empty,
prints their SHA-256 and sizes, then rebuilds the prices file. The second rebuilds it from
files that were already downloaded. Only energy-prices.json is written, and only after every
source has been parsed and checked; on any surprise the script exits non-zero and writes
nothing.

Downloaded files are untrusted data: they are parsed, never executed. Run with ``python -I``.
The parsing rules live in build_lookups.py, next to this file.
"""

# Command-line tool: it prints its report.
# ruff: noqa: T201

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import sys
import urllib.request
import zipfile
from collections import Counter
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from types import ModuleType
from typing import Any, Final
from xml.etree import ElementTree

SCRIPTS: Final = Path(__file__).resolve().parent
DEFAULT_OUT: Final = SCRIPTS.parent / "data" / "lookups" / "energy-prices.json"
USER_AGENT: Final = "carpool-eval-dev/0.1 (offline price snapshot refresh)"
TIMEOUT_SECONDS: Final = 60
MAX_DOWNLOAD_BYTES: Final = 20 * 1024 * 1024

# Local name -> URL. The bulletin link is the Commission's "Prices with taxes latest prices"
# file; its id has stayed the same while the content changes weekly.
SOURCES: Final = {
    "wob.xlsx": "https://energy.ec.europa.eu/document/download/264c2d0f-f161-4ea3-a777-78faae59bea0_en",
    "eia.html": "https://www.eia.gov/petroleum/gasdiesel/",
    "tn.html": (
        "https://www.energiemines.gov.tn/fr/themes/energie/hydrocarbures/"
        "prix-et-marges-des-produits-petroliers/"
    ),
}

# Everything a malformed or changed source can raise while it is parsed.
PARSE_ERRORS: Final = (
    ValueError,
    KeyError,
    IndexError,
    StopIteration,
    UnicodeDecodeError,
    zipfile.BadZipFile,
    ElementTree.ParseError,
)

type Record = dict[str, Any]
type Fetch = Callable[[str], bytes]


class RefreshError(Exception):
    """The refresh stopped; nothing was written."""


def load_build_lookups() -> ModuleType:
    """build_lookups.py from this directory (``-I`` leaves the script directory off sys.path)."""
    spec = importlib.util.spec_from_file_location("build_lookups", SCRIPTS / "build_lookups.py")
    if spec is None or spec.loader is None:
        raise RefreshError("cannot load build_lookups.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def fetch(url: str) -> bytes:
    """GET over HTTPS with a timeout and a size cap; any HTTP error stops the refresh."""
    if not url.startswith("https://"):
        raise RefreshError(f"refusing a non-HTTPS URL: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})  # noqa: S310
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as response:  # noqa: S310
        final = response.geturl()
        if not final.startswith("https://"):
            raise RefreshError(f"{url} redirected to a non-HTTPS URL: {final}")
        data: bytes = response.read(MAX_DOWNLOAD_BYTES + 1)
    if len(data) > MAX_DOWNLOAD_BYTES:
        raise RefreshError(f"{url} is larger than {MAX_DOWNLOAD_BYTES} bytes")
    if not data:
        raise RefreshError(f"{url} returned an empty body")
    return data


def utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def download(directory: Path, get: Fetch = fetch) -> str:
    """Download every source into a new or empty directory. Returns the retrieval time."""
    if directory.exists() and (not directory.is_dir() or any(directory.iterdir())):
        raise RefreshError(f"{directory} must be a new or empty directory")
    directory.mkdir(parents=True, exist_ok=True)
    for name, url in SOURCES.items():
        data = get(url)
        with (directory / name).open("xb") as handle:  # never overwrite
            handle.write(data)
        print(f"input  {hashlib.sha256(data).hexdigest()}  {name}  {len(data)} bytes  {url}")
    # The time the last download finished: every file was fetched by then.
    return utc_now()


def check_retrieved_at(value: str) -> str:
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        raise RefreshError(f"--retrieved-at is not an RFC 3339 time: {value!r}") from None
    if moment.tzinfo is None:
        raise RefreshError("--retrieved-at needs a time zone")
    if moment > datetime.now(UTC):
        raise RefreshError("--retrieved-at is in the future")
    return value


def newest_dates(records: Sequence[Record]) -> dict[str, str]:
    newest: dict[str, str] = {}
    for record in records:
        provider = record["provider_id"]
        newest[provider] = max(newest.get(provider, ""), record["observed_on"])
    return newest


def read_existing(path: Path) -> list[Record]:
    if not path.is_file():
        return []
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise RefreshError(f"cannot read the current {path.name}: {exc}") from None
    if not isinstance(value, list):
        raise RefreshError(f"the current {path.name} is not a JSON array")
    return value


def report(old: Sequence[Record], new: Sequence[Record]) -> None:
    def key(record: Record) -> tuple[str, str, str]:
        return record["country"], record["energy_type"], record["grade"]

    before = {key(r): r for r in old}
    after = {key(r): r for r in new}
    for item in sorted(before.keys() | after.keys()):
        was, now = before.get(item), after.get(item)
        if was is None or now is None:
            print(f"  {'added' if was is None else 'removed'}: {' / '.join(item)}")
        elif (was["amount"], was["observed_on"]) != (now["amount"], now["observed_on"]):
            print(
                f"  {' / '.join(item)}: {was['amount']} ({was['observed_on']}) -> "
                f"{now['amount']} ({now['observed_on']}) {now['currency']}/{now['per_unit']}"
            )


def refresh(
    directory: Path,
    retrieved_at: str,
    out: Path,
    *,
    tn_effective: date,
    allow_older: bool,
) -> list[Record]:
    """Parse the three files and replace ``out``; on any error nothing is written."""
    build = load_build_lookups()
    stats: Counter[str] = Counter()
    try:
        prices: list[Record] = build.build_prices(
            directory / "wob.xlsx",
            directory / "eia.html",
            directory / "tn.html",
            retrieved_at,
            stats,
            tn_effective,
        )
    except FileNotFoundError as exc:
        raise RefreshError(f"missing source file: {exc.filename}") from None
    except PARSE_ERRORS as exc:
        raise RefreshError(f"unexpected source format: {type(exc).__name__}: {exc}") from None
    providers = Counter(p["provider_id"] for p in prices)
    if set(providers) != {"eu_oil_bulletin", "us_eia", "tn_ministry_energy"}:
        raise RefreshError(f"unexpected providers in the result: {dict(providers)}")

    old = read_existing(out)
    previous, current = newest_dates(old), newest_dates(prices)
    went_back = {p: (previous[p], d) for p, d in current.items() if d < previous.get(p, "")}
    if went_back and not allow_older:
        raise RefreshError(
            f"a source is older than the committed file {went_back}; "
            "check the download, or pass --allow-older-dates"
        )

    data: bytes = build.json_lines(prices)
    temporary = out.with_name(out.name + ".tmp")
    temporary.write_bytes(data)
    temporary.replace(out)
    print(f"output {hashlib.sha256(data).hexdigest()}  {out.name}  {len(data)} bytes")
    print(f"[prices] records={len(prices)} {dict(providers)}")
    print(f"  newest observed_on {current} (was {previous or 'no file'})")
    print(f"  {dict(stats)}")
    report(old, prices)
    return prices


def main(argv: Sequence[str] | None = None, get: Fetch = fetch) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--download-dir", type=Path, help="new or empty directory to download into")
    source.add_argument("--from-dir", type=Path, help="directory with wob.xlsx, eia.html, tn.html")
    parser.add_argument(
        "--retrieved-at", help="download time (RFC 3339, with zone); --from-dir only"
    )
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT, help=f"default {DEFAULT_OUT}")
    parser.add_argument(
        "--tn-effective-date",
        type=date.fromisoformat,
        help="accept this newest effective date in the Tunisian table, after reading it by hand",
    )
    parser.add_argument(
        "--allow-older-dates",
        action="store_true",
        help="accept a source whose newest date is older than in the committed file",
    )
    args = parser.parse_args(argv)
    if (args.from_dir is None) != (args.retrieved_at is None):
        parser.error("--retrieved-at is required with --from-dir and not allowed otherwise")
    try:
        tn_effective = args.tn_effective_date or load_build_lookups().TN_EFFECTIVE
        if args.download_dir is not None:
            directory: Path = args.download_dir
            retrieved_at = download(directory, get)
        else:
            directory = args.from_dir
            retrieved_at = check_retrieved_at(args.retrieved_at)
        print(f"retrieved_at {retrieved_at}")
        refresh(
            directory,
            retrieved_at,
            args.out,
            tn_effective=tn_effective,
            allow_older=args.allow_older_dates,
        )
    except (RefreshError, OSError) as exc:
        print(f"error: {exc}; {args.out} was not changed", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
