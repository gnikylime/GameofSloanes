# Game of Sloanes • stage 1
Python 3.10+ and NumPy. From this directory, replace REPO with the path to a checkout containing README.md and CurrentBestPackings.

    python3 -m pip install numpy
    python3 test_packings.py REPO
    python3 packings.py REPO
    python3 packings.py REPO /path/to/3x8_ABC.txt --export preview

The first script checks published values and lower bounds, independently tries all deletions and confirms that no deletion beats the next smaller record. The second writes audit.csv in the working directory (overwriting that report). The last command also creates a fresh directory with winning files and changes.tsv (dimension, count, creator, coherence, status, retained one-based original column indices). Multiple paths without --export are independent previews against the same baseline. No repository writes are required. Check the match column before relying on a changed baseline.

Each input has 2dn decimal lines, real vectors followed by imaginary vectors. New files require three to five ASCII letters, d >= 2, n >= d+2, and absolute norm error <= 1e-8. Legacy names and nonzero unnormalized vectors are supported in the baseline. All vectors are normalized for computation. Scores use double precision before display rounding. Borderline improvements within floating-point error of 1e-8 merit manual verification.

After a win, test the best single-vector deletion only if the smaller size is listed and falls in the regular range (2 ≤ d ≤ 7 and d + 2 ≤ n − 1 ≤ 49). For example, 5×50 triggers a comparison with 5×49, while 16×80 stops without testing 16×79. After each eligible win, try deleting either endpoint of a maximizing pair. Any other deletion leaves that pair intact. If no deletion lowers the maximum, drop the last vector. For tied strict reductions choose the first endpoint encountered. This is greedy, with no search across later ties. Stop at the first loss, missing record or table boundary. Only a directly submitted unlisted size needs review for a missing record. No claim of optimality is inferred.

## Snapshot e43ad02ab7830cb7d0352d9e415c99f7f2014077
296/296 published coherences match. All 296 deletion minima agree with exhaustive search. 14 packings improve by at least 1e-8 on deletion, including zero of the 61 AUTO files. No existing smaller record is beaten. Six legacy files have been normalized and the 5x85_BGMPV.txt link corrected in the accompanying repository update. Lower bounds, paper claims, the submission website and publication workflow are outside this numerical check.

## Prepare a leaderboard change

Run from the repository root with Python and NumPy. Start with a new preview directory.

    python engine/update_board.py /path/to/3x8_ABCDE.txt --preview review
    python engine/test_update_board.py
    python engine/test_packings.py .

The preview copies the board, README and any existing history. It evaluates one file against the local checkout. Discard the preview if any step fails. A successful update replaces only winning records, keeps existing lower bounds and adds one JSON line per win to packing-history.jsonl. Each line records the original one-based indices, source and parent, old and new scores, creator and supporting links. A missing size needs separate review. A comparison within 1e-14 of the improvement threshold stops for precision review.

Additional options apply to both preview and publication.

- `--github https://github.com/OWNER/REPOSITORY` links the code. The same option accepts a MinMax Arena complex packing problem or instance URL.
- `--paper https://arxiv.org/abs/YYMM.NNNNN` or an HTTPS DOI or Zenodo paper record link adds a paper link to Notes and the Papers section.
- `--claim conjectural`, `--claim proposed` (◇) or `--claim proven` (○) requires a paper. Reserve ○ for a proof published in a peer-reviewed journal or verified in Lean. The default is ordinary. Check the paper and claim manually. Link validation only checks format. Derived rows cite the source without inheriting optimality.

### Maintainer publication

After reviewing the preview, replacing `--preview review` with `--pr` requests a fresh clone of dev/packing-engine, recomputation, a push to a new packing branch and a draft pull request targeting dev/packing-engine. This requires Git with a configured author and HTTPS push access plus an authenticated GitHub CLI. A losing submission creates no branch. The command checks for a changed base before pushing. Recheck against any later base changes before merging. If draft creation fails after the push, use the printed branch name to recover. No automatic merge is performed.

Run this command only in a trusted maintainer environment. Public upload handling, resource limits, automated triggering and independent verification of mathematical claims are outside this CLI.

## Contributor interface and review queue

Start a local demo from the repository root with Python 3.12 and NumPy 2.3.5.

    python engine/intake.py --spool ../private-packing-queue

Open http://127.0.0.1:8080/ and select a text file. Checking transmits coordinates for calculation without creating a ticket. A winning contributor may add supporting links and send the packing for review. No GitHub account is needed. The server validates the submission again and stores a private JSON file named after the receipt. This does not open a PR.

On a trusted maintainer machine, substitute the actual receipt filename and a new preview directory.

    python engine/intake.py --review ../private-packing-queue/RECEIPT.json --preview review

After verifying claims, use the same command with --pr in place of --preview to recompute against the remote development branch and open a draft. Keep the queue outside any published directory. Archive processed tickets privately.

The loopback server is for local testing. Before public deployment, use a production WSGI server with intake.application(intake.ROOT, private_directory), HTTPS, rate limits, request timeouts, restricted storage and disk quotas. Keep GitHub credentials off this server. Reload workers after board updates because scores are audited and loaded at startup. Current intake limits are 2 MB encoded JSON, n at most 512 and dn at most 50,000. Larger or unlisted sizes need manual review.

The Packing checks workflow runs read-only on pushes and pull requests involving main or dev/packing-engine. It tests the board, updater and submission endpoints. It does not publish entries.

## GitHub-only operation

The GitHub workflow is independent of the optional Python web server. GitHub Pages serves a static checker. Submissions go through public pull requests. No server credentials or personal tokens are needed.

### Activation after review

1. Review the branch and merge into main when ready. The submission workflow uses trusted main and listens only for input PRs affecting SubmittedPackings/. In Settings → Actions → General, allow GitHub Actions to create pull requests if permitted. Do not grant write tokens to fork workflows. The submission workflow declares only the permissions it needs.
2. In Settings → Pages select GitHub Actions as source. In Settings → Secrets and variables → Actions → Variables set PACKING_PAGES to true. Run Publish Game of Sloanes on main once. Later pushes to main rebuild the site. The repository variable prevents deployment until explicitly enabled.
3. First test with a renamed incumbent and expect a no-improvement comment. Test a winner in a disposable copy before relying on unattended draft creation. The repository guard in submissions.yml must match the copy for such a test.

### Review procedure

The input PR supplies data only. Keep the `audit` check required on main. Upload-only PRs skip the entire audit workflow, leaving that check pending and blocking direct merges. This also affects deletion-only cleanup. Mixed PRs still run the guard, which rejects additions and edits under SubmittedPackings. Never merge an input PR. The trusted workflow reads file blobs through the GitHub API, validates numeric content and recomputes scores. No head checkout or fork scripts run in the privileged workflow. The read-only regression workflow runs separately. A winning input produces a draft targeting main and a comment on the original. GitHub may prompt you to approve checks on the generated draft.

Check any attribution review warning before merging. Confirm permission for proxy submissions and first notes on established labels. Older labels are not automatically assigned to the first account to reuse them.

Verify the source head, latest description, attribution, proposed changes, current baseline, links and any mathematical evidence. Review all AUTO rows and the history log. When main changes, wait for **Refresh packing drafts**. It rebuilds each pending bot proposal from the original coordinates on the new baseline and updates the same branch without force-pushing. GitHub may require approval to run the checks again. Review the refreshed comparison before merging. If no improvements remain, only the obsolete proposal closes. If the input changed, use its newest draft. To retry after a failed refresh, run **Refresh packing drafts** on main from Actions. Do not edit the generated branch or resolve history conflicts by hand. Merge only the final generated change. After Pages succeeds, the acknowledgement job checks the merged bot draft, input commit and description against the publication receipt in the history log. It thanks the submitter and closes the unchanged original without deleting the branch. For older submissions without a receipt, close the original manually. Re-running Pages retries incomplete acknowledgements. Unlisted sizes and very close comparisons need manual attention. The older CLI --pr command still targets dev/packing-engine for development trials.

### Local site and regression checks

Run from the root using a fresh output directory, Python 3.12, NumPy 2.3.5 and Node 20 or later.

    python engine/test_packings.py .
    python -m unittest discover -s engine
    python engine/build_site.py _site
    node engine/test_site.cjs _site
    python -m http.server 8000 --bind 127.0.0.1 --directory _site

Open http://127.0.0.1:8000/ to inspect the static output. Do not commit the generated directory.
