import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from update_board import check, publish, update, validate


class BoardTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.board = self.root / "README.md"
        self.folder = self.root / "CurrentBestPackings"
        self.folder.mkdir()
        rows = []
        for n in (4, 5, 6):
            name = f"2x{n}_OLD.txt"
            np.savetxt(self.folder / name, np.r_[np.tile([1, 0], n), np.zeros(2*n)])
            rows.append(f'<tr><td>2</td><td>{n}</td><td>1.00000000</td><td>0.50000000</td>'
                        f'<td>OLD</td><td><a href="CurrentBestPackings/{name}">File</a></td>'
                        '<td>&#9651;</td></tr>')
        self.board.write_text("Intro\n" + "\n".join(rows) + "\nLast updated: 2026-01-01\n<h3>Papers</h3>")
        a = np.deg2rad([0, 45, 90, 135, 2, 3])
        self.source = self.root / "2x6_AbCdE.txt"
        np.savetxt(self.source, np.r_[np.column_stack([np.cos(a), np.sin(a)]).ravel(), np.zeros(12)])

    def test_propagation_and_replay(self):
        paper = "https://arxiv.org/abs/1907.07848"
        changes = update(self.root, self.source, "conjectural", paper, "https://github.com/test/example")
        self.assertEqual([c["status"] for c in changes], ["submitted", "AUTO", "AUTO"])
        text = self.board.read_text()
        self.assertEqual(text.count("&#9651;"), 1)
        self.assertEqual(text.count("<td>AUTO</td>"), 2)
        self.assertEqual(text.count("<td>AbCdE</td>"), 1)
        self.assertEqual(changes[1]["creator"], "AbCdE")
        self.assertEqual(text.count("0.50000000"), 3)
        self.assertEqual(text.count("GitHub"), 3)
        self.assertEqual(text.count(paper), 5)
        self.assertFalse(list(self.folder.glob("*OLD*")))
        self.assertEqual(changes[2]["parent"], "2x5_AbCdE.txt")
        self.assertEqual(update(self.root, self.source), [])
        self.assertEqual(self.board.read_text(), text)

    def test_proposed_proof(self):
        update(self.root, self.source, "proposed", "https://arxiv.org/abs/1907.07848")
        self.assertEqual(self.board.read_text().count("&#9671;"), 1)
        self.assertEqual(self.board.read_text().count("AUTO"), 2)

    def test_reject_bad_metadata(self):
        for claim in ("conjectural", "proposed", "proven"):
            with self.assertRaises(ValueError):
                validate(claim, "", "https://github.com/test/example")
        with self.assertRaises(ValueError):
            validate("ordinary", "", 'https://github.com/test/example"><script>')
        validate("proven", "https://doi.org/10.1234/test", "")

    def test_audit_blocks_bad_baseline(self):
        self.board.write_text(self.board.read_text().replace("1.00000000", "0.90000000"))
        with self.assertRaises(ValueError):
            check(self.root)

    @patch("update_board.command")
    def test_stale_base(self, run):
        run.side_effect = ["", "", "", "", "new refs/heads/dev/packing-engine", "old"]
        with self.assertRaises(RuntimeError):
            publish(self.root, [{"file": self.source.name}], "review")
        self.assertEqual(run.call_count, 6)

    @patch("update_board.command", return_value="same")
    def test_draft_only(self, run):
        publish(self.root, [{"file": self.source.name}], "review")
        args = run.call_args.args
        self.assertIn("--draft", args)
        self.assertEqual(args[args.index("--base")+1], "dev/packing-engine")


if __name__ == "__main__":
    unittest.main()
