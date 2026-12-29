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
        self.pr = dict(changed_files=1, user={"id": 123}, body="Claim: ordinary\nPaper:\nGitHub:",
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

    def test_already_published(self):
        with tempfile.TemporaryDirectory() as tmp:
            from shutil import copytree
            root = Path(tmp)
            copytree(sub.ROOT/"CurrentBestPackings", root/"CurrentBestPackings")
            (root/"CurrentBestPackings/2x4_etf.txt").rename(root/"CurrentBestPackings/2x4_ABCDE.txt")
            (root/"README.md").write_text((sub.ROOT/"README.md").read_text().replace("2x4_etf.txt", "2x4_ABCDE.txt"))
            wins, report = sub.prepare(root, self.pr, self.files, lambda sha: self.blob)
        self.assertIn("Already on the leaderboard", sub.input_message(wins, report))
        self.assertNotIn("no new record", sub.input_message(wins, report))

    def test_no_mention_without_improvement(self):
        event = self.root/"event"
        event.write_text(json.dumps(dict(number=42, pull_request=self.pr)))
        env = dict(GITHUB_EVENT_PATH=str(event), GITHUB_STEP_SUMMARY=str(self.root/"summary"),
                   GITHUB_RUN_ID="51", GITHUB_RUN_ATTEMPT="1")
        with patch.dict(os.environ, env), patch.object(sub, "api", side_effect=[
                self.files, self.pr, self.blob]), patch.object(sub, "gh") as gh:
            sub.main()
        gh.assert_called_once()
        self.assertIn("No automatic update", gh.call_args.args[-1])
        self.assertNotIn("@gnikylime", gh.call_args.args[-1])

    def test_feedback_and_cleanup(self):
        event = self.root/"event"
        self.pr["body"] = "Claim: ordinary\nPaper:\nGitHub: https://example.org"
        event.write_text(json.dumps(dict(number=42, pull_request=self.pr)))
        with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event), GITHUB_RUN_ID="51", GITHUB_RUN_ATTEMPT="1"), \
                patch.object(sub, "api", side_effect=[self.files,self.pr,self.blob]), \
                patch.object(sub, "gh") as gh:
            with self.assertRaises(ValueError):
                sub.main()
            self.assertIn("SUBMISSION_INSTRUCTIONS.md", gh.call_args.args[-1])
            self.assertNotIn("@gnikylime", gh.call_args.args[-1])
            self.assertIn("retry", gh.call_args.args[-1])
            self.assertIn("Do not merge", gh.call_args.args[-1])
        self.files[0]["status"] = "removed"
        with patch.dict(os.environ, GITHUB_EVENT_PATH=str(event)), \
                patch.object(sub, "api", return_value=self.files), patch.object(sub, "gh") as gh:
            sub.main()
            gh.assert_not_called()

    def test_draft(self):
        self.pr["body"] += "\r\nAdditional note: Ada, with Claude."
        folder = self.root/"CurrentBestPackings"
        folder.mkdir()
        np.savetxt(folder/"2x4_OLD.txt", np.r_[np.tile([1,0],4),np.zeros(8)])
        (self.root/"README.md").write_text(
            '<!-- creator credits -->\n<tr><td>2</td><td>4</td><td>1.00000000</td><td>0.57735027</td>'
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
        receipt = json.loads((self.root/"packing-history.jsonl").read_text())["publication"]
        self.assertEqual(receipt, dict(creator_account_id=123, number=42, sha="a"*40, description=sub.digest(self.pr["body"]),
                                       branch="packing/submission-42-51-1"))
        self.assertIn('data-creator="ABCDE">Ada, with Claude.', (self.root/"README.md").read_text())
        self.assertIn("--draft",gh.call_args_list[0].args)
        body = gh.call_args_list[0].args[-1]
        self.assertTrue(body.startswith("Source #42 at " + "a"*40 + "."))
        self.assertEqual(body.count("@gnikylime"), 1)
        self.assertNotIn("@gnikylime", gh.call_args_list[-1].args[-1])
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


class Publication(unittest.TestCase):
    def setUp(self):
        import publication
        self.pub = publication
        self.pr = dict(number=42, state="open", head={"sha":"a"*40}, base={"ref":"main"}, body="Claim: ordinary")
        self.receipt = dict(number=42, branch="packing/submission-42-51-1", sha="a"*40,
                            description=sub.digest(self.pr["body"]))
        self.draft = dict(number=43, merged_at="2026-12-29", user={"login":publication.BOT},
                          head=dict(ref=self.receipt["branch"], repo=dict(full_name=sub.REPO)),
                          body=f"Source #42 at {'a'*40}. Review only the latest proposal.")

    def test_acknowledge_and_close(self):
        with patch.object(self.pub, "api", side_effect=[[self.draft], [], self.pr, {}, self.pr, {}]) as api:
            self.pub.finish(self.receipt)
        comment = api.call_args_list[3]
        self.assertEqual(comment.args, ("issues/42/comments",))
        self.assertIn(self.pub.SITE, comment.kwargs["body"])
        self.assertIn("#43", comment.kwargs["body"])
        api.assert_called_with("pulls/42", state="closed")

    def test_retry_after_comment(self):
        prior = dict(user={"login":self.pub.BOT}, body="<!-- packing-published-43 -->")
        with patch.object(self.pub, "api", side_effect=[[self.draft], [prior], self.pr, self.pr, {}]) as api:
            self.pub.finish(self.receipt)
        self.assertEqual([c.kwargs for c in api.call_args_list if c.kwargs], [{"state":"closed"}])

    def test_skip_changed_and_unmerged(self):
        for changed in [dict(body="new"), dict(head={"sha":"b"*40}), dict(state="closed")]:
            with patch.object(self.pub, "api", side_effect=[[self.draft], [], self.pr | changed]) as api:
                self.pub.finish(self.receipt)
            self.assertFalse(any(c.kwargs for c in api.call_args_list))
        for changed in [dict(merged_at=None), dict(user={"login":"other"}), dict(body="wrong source")]:
            with patch.object(self.pub, "api", return_value=[self.draft | changed]) as api:
                self.pub.finish(self.receipt)
            self.assertEqual(api.call_count, 1)

    def test_revision_after_comment(self):
        with patch.object(self.pub, "api", side_effect=[[self.draft], [], self.pr, {}, self.pr | {"body":"new"}]) as api:
            self.pub.finish(self.receipt)
        self.assertFalse(any("state" in c.kwargs for c in api.call_args_list))

    def test_reconcile_only_published_records(self):
        row = dict(status="submitted", file="2x4_ABC.txt", publication=self.receipt)
        with patch.object(Path, "read_text", return_value="{}\n"+json.dumps(row)), \
                patch.object(Path, "is_file", return_value=True) as exists, \
                patch.object(self.pub, "api", return_value=[self.pr]), patch.object(self.pub, "finish") as finish:
            self.pub.main()
            finish.assert_called_once_with(self.receipt)
            exists.return_value = False
            self.pub.main()
            finish.assert_called_once()


class CreatorNotes(unittest.TestCase):
    def test_optional_and_length(self):
        from creator_notes import parse_note
        template = (sub.ROOT / ".github/pull_request_template.md").read_text()
        self.assertEqual(sub.metadata(template)["note"], "")
        self.assertEqual(sub.metadata("Claim: ordinary\nPaper:\nGitHub:")["note"], "")
        self.assertEqual(parse_note("Additional note: " + "é"*100), "é"*100)
        for bad in ("X"*101, "https://example.org", "www.example.org", "<b>Joe</b>",
                    "[link](url)", "name\u202e", "Joe\nAdditional note: Ana"):
            with self.assertRaises(ValueError):
                parse_note("Additional note: " + bad)

    def test_credit_preserves_sources(self):
        from creator_notes import add_credit, render_credits
        readme = (sub.ROOT / "README.md").read_text()
        page = (sub.ROOT / "site/index.html").read_text()
        self.assertEqual(add_credit(readme, "SGO", "Shivang Goria, with Claude."), readme)
        note = "Zoë O’Neil & José, with GPT-5.6"
        with self.assertRaisesRegex(ValueError, "Shivang Goria, with Claude"):
            add_credit(readme, "SGO", note)
        changed = add_credit(readme, "Zoe", note)
        self.assertEqual(add_credit(changed, "Zoe", note), changed)
        result = render_credits(changed, page)
        self.assertIn("Zoë O’Neil &amp; José", result)
        self.assertIn("https://github.com/shivanggoria/24-lines", result)
        self.assertEqual(result.count("<dt>SGO</dt>"), 1)

    def test_credit_policy(self):
        from creator_notes import add_credit, review_credit
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = "<!-- creator credits -->"
            page = root / "README.md"
            page.write_text(marker)
            self.assertEqual(review_credit(root, "ABC", "", 1), (1, ""))
            page.write_text("<td>ABC</td>" + marker)
            self.assertIn("Confirm", review_credit(root, "ABC", "Alice", 1)[1])
            row = dict(creator="ABC", status="submitted", publication={"creator_account_id": 1})
            (root/"packing-history.jsonl").write_text(json.dumps(row))
            self.assertEqual(review_credit(root, "ABC", "", 1), (1, ""))
            owner, message = review_credit(root, "ABC", "", 2)
            self.assertEqual(owner, 1)
            self.assertIn("permission", message)
            original = add_credit(marker, "ABC", "AliceBravo withChatGPT")
            self.assertEqual(add_credit(original, "ABC", ""), original)
            self.assertEqual(add_credit(original, "ABC", "AliceBravo withChatGPT"), original)
            with self.assertRaises(sub.CreditConflict) as caught:
                add_credit(original, "ABC", "Bob")
            self.assertEqual(str(caught.exception),
                "The creator label `ABC` is already associated with a different note, namely "
                "`AliceBravo withChatGPT`. Please choose another three-to-five-letter creator label or use the existing note.")
            for label in ("auto", "EtF", "MUB", "sic", "LEV", "orth"):
                with self.assertRaisesRegex(ValueError, "reserved"):
                    review_credit(root, label, "", 1)


class HumanFeedback(unittest.TestCase):
    def test_separate_submission_and_review_actions(self):
        wins = [{"status": "submitted"}, {"status": "AUTO"}]
        url = "https://github.com/gnikylime/GameofSloanes/pull/68"
        note = sub.input_message(wins, "results", url)
        self.assertIn("1 submitted packing improved", note)
        self.assertIn("1 AUTO record", note)
        self.assertIn(f"[review the leaderboard update]({url})", note)
        self.assertIn("Leave it open", note)
        self.assertIn("pending `audit`", note)
        self.assertNotIn("@gnikylime", note)

    def test_outcomes_without_drafts(self):
        self.assertIn("no new record", sub.input_message([], "No automatic update."))
        self.assertIn("Manual review needed", sub.input_message([], "Unlisted size"))
