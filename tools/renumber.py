#!/usr/bin/env python3
"""Take retired claims out of the data and renumber the rest without gaps.

Claims in use become C-001, C-002 ... in their present order, and lines become
L-01, L-02 ... in theirs. Lines and review notes are updated to the new numbers.
Retired claims are written to a separate file you name, with their old numbers,
so nothing is lost; they no longer appear in data/claims.json.

Usage:
  python3 tools/renumber.py --retired-to PATH [--map-to PATH]

  --retired-to  where to write the retired claims (JSON). Required.
  --map-to      where to write the old -> new numbers (JSON). Optional.

Renumbering changes every claim's address, so old links and printed books
will point to different claims. Record each renumbering in CHANGELOG.md.
Uses only the Python standard library.
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import review  # noqa: E402  (shares the file format of data/claims.json)


def renumber(doc):
    """Return (new document, retired claims, {old id: new id})."""
    live = [c for c in doc["claims"] if not c.get("retired")]
    retired = [c for c in doc["claims"] if c.get("retired")]
    ids = {c["id"]: f"C-{n:03d}" for n, c in enumerate(live, 1)}
    claims = [{**c, "id": ids[c["id"]]} for c in live]
    lines = [{"id": f"L-{n:02d}", "claims": [ids[i] for i in line["claims"]]}
             for n, line in enumerate(doc.get("lines", []), 1)]
    for line, old in zip(lines, doc.get("lines", [])):
        ids[old["id"]] = line["id"]
    return {**doc, "lines": lines, "claims": claims}, retired, ids


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--retired-to", required=True, type=Path)
    ap.add_argument("--map-to", type=Path)
    args = ap.parse_args()

    doc = review.read_doc()
    new, retired, ids = renumber(doc)
    if args.retired_to.exists():
        sys.exit(f"{args.retired_to} already exists; choose another name.")
    args.retired_to.write_text(json.dumps(retired, ensure_ascii=False, indent=2) + "\n", "utf-8")
    review.write_doc(new)

    notes = review.notes_path()
    if notes.exists():
        old = json.loads(notes.read_text("utf-8"))
        # A retired claim's note keeps its old number, marked, so it cannot attach to a new claim.
        notes.write_text(json.dumps({ids.get(k, f"retired {k}"): v for k, v in old.items()},
                                    ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")
    if args.map_to:
        args.map_to.write_text(json.dumps(ids, indent=1) + "\n", "utf-8")
    print(f"{len(new['claims'])} claims now C-001 to C-{len(new['claims']):03d}; "
          f"{len(retired)} retired claims written to {args.retired_to}.")


if __name__ == "__main__":
    main()
