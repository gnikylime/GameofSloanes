"""Merge gate: every changed record must improve on the base and appear in the history log.

Usage: python engine/record_guard.py [BASE_REVISION]   (default HEAD^1)
"""
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from packings import ROW, STEP, gram, improves, read

ROOT = Path(__file__).resolve().parents[1]
SAME = 1e-12
FIELDS = {"file", "replaced", "previous", "coherence"}


def board(root):
    """Map (d, n) to (filename, full-precision coherence) for every README row."""
    records = {}
    for d, n, _, name in ROW.findall((root / "README.md").read_text()):
        x, _, _ = read(root / "CurrentBestPackings" / name, True)
        records[int(d), int(n)] = name, float(gram(x).max())
    return records


def history(root):
    entries = []
    lines = (root / "packing-history.jsonl").read_text().splitlines()
    for number, line in enumerate(lines, 1):
        entry = json.loads(line)
        missing = FIELDS - entry.keys()
        if missing:
            raise ValueError(f"packing-history.jsonl line {number} lacks {sorted(missing)}")
        entries.append(entry)
    return entries


def size(name):
    d, n = re.match(r"(\d+)x(\d+)_", name).groups()
    return int(d), int(n)


def check_record(key, before, after, entries):
    """Follow the new history entries for one size from the base record to the head record."""
    label = f"{key[0]}x{key[1]}"
    if before is None or after is None:
        return [f"{label}: history entries need a record on both the base and the new board."]
    (old_file, old_mu), (new_file, new_mu) = before, after
    if not entries:
        if new_file == old_file and abs(new_mu - old_mu) <= SAME:
            return []
        return [(f"{label}: record changed from {old_file} ({old_mu:.15g}) to {new_file} "
                 f"({new_mu:.15g}) without a packing-history.jsonl entry.")]
    errors = []
    file, mu = old_file, old_mu
    for entry in entries:
        if entry["replaced"] != file or abs(entry["previous"] - mu) > SAME:
            errors.append(f"{label}: history entry for {entry['file']} does not continue from "
                          f"{file} ({mu:.15g}).")
        if not improves(mu, entry["coherence"]):
            errors.append(f"{label}: {entry['file']} ({entry['coherence']:.15g}) does not improve "
                          f"{mu:.15g} by {STEP}.")
        file, mu = entry["file"], entry["coherence"]
    if file != new_file or abs(mu - new_mu) > SAME:
        errors.append(f"{label}: last history entry {file} ({mu:.15g}) does not match the "
                      f"table record {new_file} ({new_mu:.15g}).")
    return errors


def compare(base, head):
    """Return every problem with the record changes from the base checkout to the head."""
    old, new = board(base), board(head)
    before, after = history(base), history(head)
    errors = []
    kept, added = 0, {}
    for entry in after:
        if kept < len(before) and entry == before[kept]:
            kept += 1
        else:
            added.setdefault(size(entry["file"]), []).append(entry)
    if kept < len(before):
        errors.append("packing-history.jsonl may not edit, remove or reorder existing lines.")
        added = {}
    for key in sorted(old.keys() - new.keys()):
        errors.append(f"{key[0]}x{key[1]} was removed from the table.")
    for key in sorted((old.keys() & new.keys()) | added.keys()):
        errors.extend(check_record(key, old.get(key), new.get(key), added.get(key, [])))
    return errors


def extract(revision, target):
    archive = subprocess.check_output(["git", "archive", "--format=tar", revision, "README.md",
                                       "CurrentBestPackings", "packing-history.jsonl"], cwd=ROOT)
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        tar.extractall(target, filter="data")


def main():
    revision = sys.argv[1] if len(sys.argv) > 1 else "HEAD^1"
    with tempfile.TemporaryDirectory() as tmp:
        extract(revision, tmp)
        errors = compare(Path(tmp), ROOT)
    for error in errors:
        print(f"::error::{error}")
    if errors:
        sys.exit(1)
    print(f"Record changes since {revision} are logged improvements.")


if __name__ == "__main__":
    main()
