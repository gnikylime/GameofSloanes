import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import refresh_drafts as rd
from publication import digest


class RefreshTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        os.chdir(tmp.name)
        self.branch = "packing/submission-56-100-1"
        self.source = dict(state="open", base=dict(ref="main"), body="original", head=dict(sha="a"*40))
        self.draft = dict(state="open", base=dict(ref="main"), user=dict(login=rd.BOT), number=59,
                          body="Source #56 at " + "a"*40 + ". Initial report",
                          head=dict(ref=self.branch, repo=dict(full_name=rd.REPO)))
        rd.git("init", "-q", "-b", "main")
        rd.git("remote", "add", "origin", str(Path.cwd()))
        Path("README.md").write_text("board")
        Path("CurrentBestPackings").mkdir()
        Path("CurrentBestPackings/example.txt").write_text("example")
        self.history = Path("packing-history.jsonl")
        self.history.write_text("{}\n")
        self.commit()
        rd.git("switch", "-qc", self.branch)
        receipt = dict(number=56, sha="a"*40, branch=self.branch, description=digest("original"))
        self.row = json.dumps(dict(publication=receipt)) + "\n"
        self.history.write_text("{}\n" + self.row)
        self.tip = self.draft["head"]["sha"] = self.commit()
        rd.git("switch", "-q", "main")
        self.history.write_text('{}\n{"other":true}\n')
        self.base = self.commit()
        self.calls = []

    def commit(self):
        rd.git("add", "-A")
        rd.git("-c", "user.name=Test", "-c", "user.email=test@example.com", "commit", "-qm", "test")
        return rd.git("rev-parse", "HEAD")

    def api(self, route, **fields):
        if fields:
            self.calls.append((route, fields))
            return {}
        return {"pulls/56":self.source, "pulls/59":self.draft, "commits/main":{"sha":self.base},
                "pulls/56/files?per_page=100": []}[route]

    def test_refresh_preserves_history(self):
        def replay(root, *args):
            with (root/self.history).open("a") as out:
                out.write(self.row)
            return [1], "new comparison"
        with patch.object(rd, "api", self.api), patch.object(rd, "prepare", replay):
            rd.refresh(self.draft, self.base)
            new = rd.git("rev-parse", self.branch)
            self.assertEqual(rd.git("rev-parse", new+"^1"), self.tip)
            self.assertEqual(rd.git("rev-parse", new+"^2"), self.base)
            self.assertEqual(rd.git("show", new+":"+str(self.history)), (self.history.read_text()+self.row).strip())
            self.assertIn("new comparison", self.calls[0][1]["body"])
            self.draft["head"]["sha"] = new
            rd.refresh(self.draft, self.base)
            self.assertEqual(len(self.calls), 1)

    def test_obsolete_closes_only_draft(self):
        with patch.object(rd, "api", self.api), patch.object(rd, "prepare", return_value=([], "no win")):
            rd.refresh(self.draft, self.base)
        self.assertEqual([(route, data["state"]) for route, data in self.calls], [("pulls/59", "closed")])
        self.assertEqual(rd.git("rev-parse", self.branch), self.tip)

    def test_skip_untrusted_and_revised(self):
        with patch.object(rd, "api", self.api), patch.object(rd, "prepare") as prepare:
            self.assertIsNone(rd.identify(self.draft | {"user":{"login":"other"}}))
            self.source["body"] = "changed"
            rd.refresh(self.draft, self.base)
            prepare.assert_not_called()
            self.assertFalse(self.calls)
