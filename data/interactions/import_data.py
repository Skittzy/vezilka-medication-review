"""Rebuild from the bundled snapshot, or audit it against the official CSVs."""
import argparse
import csv
import hashlib
import json
import sqlite3
from collections import defaultdict
from contextlib import closing
from datetime import date
from itertools import combinations
from pathlib import Path
from tempfile import NamedTemporaryFile

HERE = Path(__file__).resolve().parent
DATABASE = HERE / "interactions.sqlite"
BASE = "https://ddinter2.scbdd.com/static/media/download/"
HEADER = ["DDInterID_A", "Drug_A", "DDInterID_B", "Drug_B", "Level"]
COLUMNS = HEADER + ["file", "line", "record_url"]

SCHEMA = """
PRAGMA foreign_keys = ON;
CREATE TABLE drugs (
    rxcui TEXT PRIMARY KEY NOT NULL, name TEXT NOT NULL UNIQUE,
    ddinter_id TEXT NOT NULL UNIQUE, ddinter_name TEXT NOT NULL,
    rxnorm_url TEXT NOT NULL, ddinter_url TEXT NOT NULL
);
CREATE TABLE interactions (
    drug_a TEXT NOT NULL REFERENCES drugs(ddinter_id),
    drug_b TEXT NOT NULL REFERENCES drugs(ddinter_id),
    severity TEXT NOT NULL CHECK (severity = 'Major'), source_url TEXT NOT NULL, evidence_rows TEXT NOT NULL,
    source_version TEXT NOT NULL, imported_on TEXT NOT NULL,
    PRIMARY KEY (drug_a, drug_b), CHECK (drug_a < drug_b)
);
"""


def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(path):
    # Git may check text files out with CRLF on Windows.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def audit(raw_dir, drugs, snapshot, manifest):
    names = {row["ddinter_id"]: row["ddinter_name"] for row in drugs}
    ratings = {}
    expected = {}
    for filename, checksum in manifest["files"].items():
        path = raw_dir / filename
        if digest(path) != checksum:
            raise ValueError(f"Source checksum mismatch: {filename}")
        with path.open(encoding="utf-8-sig", newline="") as stream:
            reader = csv.DictReader(stream)
            if reader.fieldnames != HEADER:
                raise ValueError(f"Unexpected columns: {filename}")
            for row in reader:
                a, b = row["DDInterID_A"], row["DDInterID_B"]
                if a in names and b in names:
                    if (row["Drug_A"], row["Drug_B"]) != (names[a], names[b]):
                        raise ValueError(f"Mapping mismatch: {filename}:{reader.line_num}")
                    pair = tuple(sorted((a, b)))
                    level = row["Level"]
                    if level not in {"Major", "Moderate", "Minor"} or ratings.setdefault(pair, level) != level:
                        raise ValueError(f"Unresolved severity: {pair}")
                    if level == "Major":
                        expected.setdefault(pair, [row[k] for k in HEADER] + [filename, str(reader.line_num)])
    if set(ratings) != set(combinations(sorted(names), 2)):
        raise ValueError("A selected pair lacks a publisher rating")
    actual = [[row[k] for k in COLUMNS[:-1]] for row in snapshot]
    if sorted(expected.values()) != sorted(actual):
        raise ValueError("Bundled rows differ from the selected official source rows")


def build(destination=DATABASE, raw_dir=None):
    manifest = json.loads((HERE / "snapshot.json").read_text(encoding="utf-8"))
    for filename in ("drugs.csv", "interactions.csv"):
        if digest(HERE / filename) != manifest["subset"][filename]:
            raise ValueError(f"Snapshot checksum mismatch: {filename}")
    drugs = read_csv(HERE / "drugs.csv")
    rows = read_csv(HERE / "interactions.csv")
    if raw_dir is not None:
        audit(raw_dir, drugs, rows, manifest)
    groups = defaultdict(list)
    for row in rows:
        pair = tuple(sorted((row["DDInterID_A"], row["DDInterID_B"])))
        groups[pair].append(row)

    with NamedTemporaryFile(dir=destination.parent, suffix=".sqlite", delete=False) as tmp:
        staging = Path(tmp.name)
    try:
        with closing(sqlite3.connect(staging)) as db, db:
            db.executescript(SCHEMA)
            db.executemany("INSERT INTO drugs VALUES (:rxcui,:name,:ddinter_id,:ddinter_name,:rxnorm_url,:ddinter_url)", drugs)
            for pair, evidence in groups.items():
                levels = {r["Level"] for r in evidence}
                if len(levels) != 1 or not all(levels):
                    raise ValueError(f"Review conflicting or missing severity for {pair}")
                first = evidence[0]
                url = first["record_url"] or BASE + first["file"]
                locations = ", ".join(f"{r['file']}:{r['line']}" for r in evidence)
                db.execute("INSERT INTO interactions VALUES (?,?,?,?,?,?,?)",
                           (*pair, first["Level"], url, locations, manifest["version"], date.today().isoformat()))
            db.execute("PRAGMA user_version = 2")
        staging.replace(destination)
    finally:
        staging.unlink(missing_ok=True)
    return len(drugs), len(groups)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--audit", type=Path, metavar="DOWNLOAD_DIR")
    args = parser.parse_args()
    drugs, pairs = build(raw_dir=args.audit)
    print(f"{DATABASE}: {drugs} ingredients, {pairs} documented pairs")
