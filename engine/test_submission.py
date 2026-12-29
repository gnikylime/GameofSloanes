import base64
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import numpy as np
import submission as sub


class Submissions(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.pr = dict(changed_files=1, body="Claim: ordinary\nPaper:\nGitHub:",
                       head={"sha": "a"*40}, state="open",
                       base={"ref":"main","repo":{"full_name":sub.REPO}})
        self.files = [dict(status="added", filename="SubmittedPackings/2x4_ABCDE.txt",
                           sha="f"*40, additions=16)]
        raw = (sub.ROOT/"CurrentBestPackings/2x4_etf.txt").read_bytes()
        self.blob = dict(size=len(raw), encoding="base64", content=base64.b64encode(raw).decode())

    def test_reject_mixed_changes(self):
        self.files[0]["filename"] = "engine/submission.py"
        with self.assertRaises(ValueError):
            sub.prepare(self.root, self.pr, self.files, lambda sha: self.blob)

    def test_claim(self):
        self.pr["body"] = "Claim: proven\nPaper:\nGitHub:"
        with self.assertRaisesRegex(ValueError, "paper"):
            sub.prepare(self.root, self.pr, self.files, lambda sha: self.blob)

    def test_no_improvement(self):
        wins, report = sub.prepare(sub.ROOT, self.pr, self.files, lambda sha: self.blob)
        self.assertEqual(wins, [])
        self.assertIn("No automatic update", report)

    def test_feedback_and_cleanup(self):
        event = self.root/"event"
        self.pr["body"] = "Claim: ordinary\nPaper:\nGitHub: https://example.org"
        event.write_text(json.dumps(dict(number=42, pull_request=self.pr)))
        with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event)), \
                patch.object(sub, "api", side_effect=[self.files,self.pr,self.blob]), \
                patch.object(sub, "gh") as gh:
            with self.assertRaises(ValueError):
                sub.main()
            self.assertIn("SUBMISSION_INSTRUCTIONS.md", gh.call_args.args[-1])
            self.assertIn("retry", gh.call_args.args[-1])
            self.assertIn("Do not merge", gh.call_args.args[-1])
        self.files[0]["status"] = "removed"
        with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event)), \
                patch.object(sub, "api", return_value=self.files), patch.object(sub, "gh") as gh:
            sub.main()
            gh.assert_not_called()

    def test_draft(self):
        folder = self.root/"CurrentBestPackings"
        folder.mkdir()
        np.savetxt(folder/"2x4_OLD.txt", np.r_[np.tile([1,0],4),np.zeros(8)])
        (self.root/"README.md").write_text(
            '<tr><td>2</td><td>4</td><td>1.00000000</td><td>0.57735027</td>'
            '<td>OLD</td><td><a href="CurrentBestPackings/2x4_OLD.txt">File</a></td>'
            '<td></td></tr>\nLast updated: 2026-01-01')
        event = self.root/"event"
        event.write_text(json.dumps(dict(number=42, pull_request=self.pr)))
        env = dict(GITHUB_EVENT_PATH=str(event), GITHUB_STEP_SUMMARY=str(self.root/"summary"),
                   GITHUB_RUN_ID="51", GITHUB_RUN_ATTEMPT="1")
        with patch.dict(os.environ,env), patch.object(sub,"ROOT",self.root), \
                patch.object(sub,"api",side_effect=[self.files,self.pr,self.blob,self.pr,{"sha":"base"}]), \
                patch.object(sub,"gh",return_value="draft") as gh, \
                patch.object(sub.subprocess,"check_output",return_value="base") as git:
            sub.main()
        self.assertIn("--draft",gh.call_args_list[0].args)
        self.assertIn("HEAD:refs/heads/packing/submission-42-51-1",git.call_args.args[0])
        self.assertTrue((folder/"2x4_ABCDE.txt").exists())


class SubmissionLinks(unittest.TestCase):
    def test_sources(self):
        from update_board import validate
        paper = "https://zenodo.org/records/24783190"
        arena = "https://minmaxarena.com/en/problems/complex-projective-packing"
        for label in ("GitHub", "GitHub/minmaxarena.com"):
            for url in (arena, arena + "/p61-d4-n11-v1", "https://github.com/example/repo"):
                fields = sub.metadata(f"Claim: ordinary\nPaper: {paper}\n{label}: {url}")
                self.assertEqual(fields["github"], url)
                validate("proposed", fields["paper"], fields["github"])
        with self.assertRaises(ValueError):
            sub.metadata(f"Claim: ordinary\nPaper:\nGitHub: {arena}\nGitHub/minmaxarena.com: {arena}")
        for bad in (paper + "/files/a.pdf", paper + "?download=1", paper + "#x",
                    paper.replace("org", "org.example"), paper.replace("https", "http"), arena):
            with self.assertRaises(ValueError):
                validate("ordinary", bad, "")
        for bad in (arena + "/download", arena + "?x", arena.replace("com/", "com@evil.org/"), paper):
            with self.assertRaises(ValueError):
                validate("ordinary", "", bad)
        with self.assertRaises(ValueError):
            validate("proven", "", arena)


class SubmissionGuard(unittest.TestCase):
    def test_paths(self):
        from submission_guard import merge_error
        for path in ("3x5_sol.txt", "wrong.txt", "SubmittedPackings/bad.csv",
                     "other/3X5_sol.txt", "Submissions/abc.txt", "CurrentBestPackings/3x5_sol.txt"):
            self.assertTrue(merge_error({path, "README.md"}, "user"))
        self.assertIsNone(merge_error({"engine/intake.py", "README.md", "site/ral-license.txt"}, "user"))
        self.assertIsNone(merge_error(set(), "user"))
        draft = {"README.md", "packing-history.jsonl", "CurrentBestPackings/3x5_sol.txt"}
        self.assertIsNone(merge_error(draft, "github-actions[bot]"))
        self.assertTrue(merge_error(draft, "human"))
        self.assertTrue(merge_error(draft | {"SubmittedPackings/bad"}, "github-actions[bot]"))

    def test_limits(self):
        with self.assertRaisesRegex(ValueError, "10"):
            sub.prepare(None, {"changed_files": 11}, [{}]*11, None)
        with self.assertRaisesRegex(ValueError, "Website"):
            sub.metadata("Website: https://example.org")
        for body in ("", "Claim: ordinary", "Claim: ordinary\nPaper:\nGitHubX:", "Claim:\nPaper:\nGitHub:"):
            with self.assertRaises(ValueError):
                sub.metadata(body)
        template = (sub.ROOT / ".github/pull_request_template.md").read_text()
        self.assertEqual(sub.metadata(template)["claim"], "ordinary")
