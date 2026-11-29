#!/usr/bin/env python3
"""Generate public statistics from the deployed CMLab publication catalog."""

from __future__ import annotations

import json
import re
import sys
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.request import Request, urlopen

SOURCE = "https://cmlab-korea.github.io/data/publications.json"
OUTPUT = Path(__file__).resolve().parent.parent / "data" / "publication-stats.js"
SCHEMA_VERSION = 2
COUNTING_POLICY = "cmlab-website-type-v1"
MAX_CATALOG_BYTES = 8_000_000
MAX_SAFE_INTEGER = 2**53 - 1
TYPE_FIELDS = {
    "Conference": "conference",
    "Journal": "journal",
    "Preprint": "under_review_or_preprints",
}


def fetch_catalog() -> object:
    request = Request(SOURCE, headers={"Accept": "application/json"})
    with urlopen(request, timeout=45) as response:
        if response.status != 200 or response.geturl() != SOURCE:
            raise ValueError("Expected HTTP 200 from the official publication catalog")
        raw = response.read(MAX_CATALOG_BYTES + 1)
    if len(raw) > MAX_CATALOG_BYTES:
        raise ValueError("Publication catalog exceeds the size limit")
    return json.loads(raw.decode("utf-8"))


def summarize(catalog: object) -> dict[str, int]:
    """Match the site's exact type-based counts, independent of status."""
    if not isinstance(catalog, list) or not catalog:
        raise ValueError("Expected a nonempty publication array")

    ids = set()
    counts = dict.fromkeys(TYPE_FIELDS.values(), 0)
    for index, paper in enumerate(catalog, start=1):
        if not isinstance(paper, dict):
            raise ValueError(f"Publication row {index} must be an object")
        paper_id = paper.get("id")
        if type(paper_id) is not int or not 1 <= paper_id <= MAX_SAFE_INTEGER:
            raise ValueError(f"Publication row {index} has an invalid id")
        if paper_id in ids:
            raise ValueError(f"Publication row {index} has a duplicate id")
        ids.add(paper_id)

        year = paper.get("year")
        status = paper.get("status")
        paper_type = paper.get("type")
        if type(year) is not int or not 1 <= year <= 9999:
            raise ValueError(f"Publication row {index} has an invalid year")
        if not isinstance(status, str) or not status.strip():
            raise ValueError(f"Publication row {index} has an invalid status")
        if not isinstance(paper_type, str) or paper_type not in TYPE_FIELDS:
            raise ValueError(f"Publication row {index} has an unknown type")

        counts[TYPE_FIELDS[paper_type]] += 1

    return {"total": counts["conference"] + counts["journal"], **counts}


def read_snapshot(output: Path) -> dict:
    if not output.exists():
        return {}
    match = re.search(r"\bvar stats = (\{[^\n]*\});", output.read_text(encoding="utf-8"))
    if not match:
        return {}
    try:
        return json.loads(match.group(1))
    except json.JSONDecodeError:
        return {}


def write_snapshot(output: Path, fields: dict) -> bool:
    previous = read_snapshot(output)
    if previous.get("updated_at") and {k: v for k, v in previous.items() if k != "updated_at"} == fields:
        return False

    payload = {**fields, "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    js = (
        "/* Generated from the deployed CMLab publication catalog. */\n"
        "(function(){\n"
        "  var stats = " + json.dumps(payload, ensure_ascii=True) + ";\n"
        "  window.CMLAB_PUBLICATION_STATS = stats;\n"
        '  if (typeof window.cmlabStatsApply === "function") window.cmlabStatsApply(stats);\n'
        "}());\n"
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=output.parent, delete_on_close=False) as temp:
        temp.write(js)
        temp.close()
        Path(temp.name).replace(output)
    return True


def main() -> int:
    try:
        counts = summarize(fetch_catalog())
        changed = write_snapshot(OUTPUT, {
            "schema_version": SCHEMA_VERSION,
            "counting_policy": COUNTING_POLICY,
            **counts,
            "source": SOURCE,
        })
    except (HTTPException, OSError, ValueError) as exc:
        print(f"ERROR: Publication statistics were not updated ({exc}).", file=sys.stderr)
        return 1
    print(f"Validated publication counts: {counts}")
    print("Updated publication snapshot." if changed else "Publication snapshot unchanged.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
