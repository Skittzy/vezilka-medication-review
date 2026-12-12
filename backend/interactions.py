"""Offline lookup for two distinct RxNorm active ingredients."""
import sqlite3
from contextlib import closing
from pathlib import Path

DATABASE = Path(__file__).resolve().parents[1] / "data/interactions/interactions.sqlite"


def lookup(rxcui_a, rxcui_b):
    """Return a sourced match, no_recorded_pair, or outside_coverage."""
    ids = (rxcui_a, rxcui_b)
    if any(not isinstance(value, str) or not value.isascii() or not value.isdigit() for value in ids):
        return {"status": "outside_coverage"}
    if rxcui_a == rxcui_b:
        return {"status": "outside_coverage", "reason": "requires_distinct_ingredients"}

    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=ro", uri=True)) as db:
        if db.execute("PRAGMA user_version").fetchone()[0] != 2:
            raise sqlite3.DatabaseError("Uninitialized interaction database")
        db.row_factory = sqlite3.Row
        covered = db.execute("SELECT ddinter_id FROM drugs WHERE rxcui IN (?, ?)", ids).fetchall()
        if len(covered) != 2:
            return {"status": "outside_coverage"}
        pair = sorted(row["ddinter_id"] for row in covered)
        record = db.execute("""
            SELECT drug_a, drug_b, severity, source_url, evidence_rows,
                   source_version, imported_on FROM interactions
            WHERE drug_a = ? AND drug_b = ?
        """, pair).fetchone()
    if record is None:
        return {"status": "no_recorded_pair", "reason": "no_major_ddinter_alert"}
    return {"status": "match", **dict(record), "attribution": "DDInter 2.0, CC BY-NC-SA 4.0"}
