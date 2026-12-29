import json
import shutil
import tempfile
import unittest
from pathlib import Path

import numpy as np
from record_guard import compare
from update_board import update

LATER_2X5 = json.dumps({"file": "2x5_OLD.txt", "replaced": "2x5_X.txt",
                        "previous": 1.5, "coherence": 1.0})
REWRITE = "packing-history.jsonl may not edit, remove or reorder existing lines."


def write_board(root):
    folder = root / "CurrentBestPackings"
    folder.mkdir(parents=True)
    rows = []
    for n in (4, 5, 6):
        name = f"2x{n}_OLD.txt"
        np.savetxt(folder / name, np.r_[np.tile([1, 0], n), np.zeros(2*n)])
        rows.append(f'<tr><td>2</td><td>{n}</td><td>1.00000000</td><td>0.50000000</td>'
                    f'<td>OLD</td><td><a href="CurrentBestPackings/{name}">File</a></td>'
                    '<td></td></tr>')
    (root / "README.md").write_text("\n".join(rows) + "\nLast updated: 2026-01-01\n<h3>Papers</h3>")
    (root / "packing-history.jsonl").write_text(json.dumps(
        {"file": "2x4_OLD.txt", "replaced": "2x4_X.txt", "previous": 1.5, "coherence": 1.0}) + "\n")


def write_packing(path, degrees):
    a = np.deg2rad(degrees)
    np.savetxt(path, np.r_[np.column_stack([np.cos(a), np.sin(a)]).ravel(), np.zeros(2*len(a))])


class RecordGuardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name) / "base"
        write_board(self.base)
        self.head = Path(tmp.name) / "head"
        shutil.copytree(self.base, self.head)
        self.source = Path(tmp.name) / "2x6_AbCdE.txt"
        write_packing(self.source, [0, 45, 90, 135, 2, 3])
        self.log = self.head / "packing-history.jsonl"

    def test_unchanged_board(self):
        self.assertEqual(compare(self.base, self.head), [])

    def test_engine_update_passes(self):
        self.assertEqual(len(update(self.head, self.source)), 3)
        self.assertEqual(compare(self.base, self.head), [])

    def test_improvement_without_history(self):
        update(self.head, self.source)
        self.log.write_text(self.log.read_text().splitlines()[0] + "\n")
        errors = compare(self.base, self.head)
        self.assertEqual(len(errors), 3)
        self.assertIn("without a packing-history.jsonl entry", errors[0])

    def test_regression(self):
        self.base, self.head = self.head, self.base
        update(self.base, self.source)
        errors = compare(self.base, self.head)
        self.assertTrue(any("2x6: record changed" in e for e in errors), errors)
        self.assertIn(REWRITE, errors)

    def test_regression_with_forged_history(self):
        best = update(self.base, self.source)[0]
        head = self.base.parent / "regressed"
        shutil.copytree(self.base, head)
        (head / "CurrentBestPackings" / best["file"]).unlink()
        identical = np.r_[np.tile([1, 0], 6), np.zeros(12)]
        np.savetxt(head / "CurrentBestPackings/2x6_BAD.txt", identical)
        readme = head / "README.md"
        readme.write_text(readme.read_text().replace(best["file"], "2x6_BAD.txt"))
        with (head / "packing-history.jsonl").open("a") as stream:
            print(json.dumps({"file": "2x6_BAD.txt", "replaced": best["file"],
                              "previous": best["coherence"], "coherence": 1.0}), file=stream)
        errors = compare(self.base, head)
        self.assertEqual(len(errors), 1)
        self.assertIn("does not improve", errors[0])

    def test_history_must_match_board(self):
        update(self.head, self.source)
        lines = self.log.read_text().splitlines()
        last = json.loads(lines[-1])
        last["coherence"] -= 1e-6
        self.log.write_text("\n".join(lines[:-1] + [json.dumps(last)]) + "\n")
        errors = compare(self.base, self.head)
        self.assertEqual(len(errors), 1)
        self.assertIn("does not match the table record", errors[0])

    def test_history_rewrite(self):
        self.log.write_text(self.log.read_text().replace("1.5", "1.25"))
        self.assertEqual(compare(self.base, self.head), [REWRITE])

    def test_merge_inserts_lines_before_newer_main_lines(self):
        for root in (self.base, self.head):
            with (root / "packing-history.jsonl").open("a") as stream:
                print(LATER_2X5, file=stream)
        update(self.head, self.source)
        lines = self.log.read_text().splitlines()
        self.log.write_text("\n".join([lines[0], *lines[2:], lines[1]]) + "\n")
        self.assertEqual(compare(self.base, self.head), [])

    def test_history_reorder(self):
        with (self.base / "packing-history.jsonl").open("a") as stream:
            print(LATER_2X5, file=stream)
        self.log.write_text(LATER_2X5 + "\n" + self.log.read_text())
        self.assertEqual(compare(self.base, self.head), [REWRITE])

    def test_removed_row(self):
        readme = self.head / "README.md"
        readme.write_text("\n".join(line for line in readme.read_text().splitlines()
                                    if "2x6_OLD" not in line))
        (self.head / "CurrentBestPackings/2x6_OLD.txt").unlink()
        self.assertEqual(compare(self.base, self.head), ["2x6 was removed from the table."])

    def test_history_without_record_change(self):
        with self.log.open("a") as stream:
            print(json.dumps({"file": "2x9_NEW.txt", "replaced": "", "previous": 1, "coherence": 0.5}),
                  file=stream)
        self.assertIn("2x9: history entries need a record", compare(self.base, self.head)[0])

    def test_incomplete_history_line(self):
        with self.log.open("a") as stream:
            print(json.dumps({"file": "2x6_NEW.txt"}), file=stream)
        with self.assertRaisesRegex(ValueError, "line 2 lacks"):
            compare(self.base, self.head)


if __name__ == "__main__":
    unittest.main()
