"""Read-only merge gate for the audit job. Never run submitted coordinates."""
import json
import os
from pathlib import Path
import re
import subprocess
import sys

DIRECTIONS = "https://github.com/gnikylime/GameofSloanes/blob/main/SUBMISSION_INSTRUCTIONS.md"
HELP = ("Add 1–10 new files of distinct sizes directly in SubmittedPackings/ only. "
        "Use names like 4x11_JdW.txt (3–5 letters) and 2dn numbers, one per line, "
        "with all real parts before all imaginary parts and unit-norm vectors. "
        "Copy the Claim, Paper and GitHub/minmaxarena.com fields from the instructions.")


def merge_error(paths, author):
    if any(p.lower().split('/')[0] == 'submittedpackings' for p in paths):
        return ("Input requests stay unmerged, even for valid packings. "
                "See the evaluator comment. Merge only the separate reviewed update.")
    # Generated drafts contain the published coordinates, README and history.
    if (author == "github-actions[bot]" and {"README.md", "packing-history.jsonl"} <= paths
            and all(p in {"README.md", "packing-history.jsonl"}
                    or p.startswith("CurrentBestPackings/") for p in paths)):
        return None
    for p in paths:
        if (p.lower().startswith("currentbestpackings/")
                or re.match(r"\d+\s*[x×]\s*\d+", Path(p).name, re.I)
                or ("/" not in p and p.lower().endswith(".txt"))
                or re.match(r"(submitted|submission|packing)[ _-]*(packing)?s?/", p, re.I)):
            return "Packing files belong in SubmittedPackings/ only. Do not edit current records directly."
    return None



def historical_import(paths, author):
    """Recognize just the reviewed pre-automation batch from PRs 11–35."""
    if author != "gnikylime" or not paths or not all(
        p.startswith("CurrentBestPackings/") or p in {
            "README.md", "site/index.html", "packing-history.jsonl", "engine/submission_guard.py"
        } for p in paths
    ):
        return False
    # Pin the base, every coordinate (including deletions), history and both pages.
    # Once main advances, this batch can no longer match.
    refs = ["HEAD^1", "HEAD:CurrentBestPackings", "HEAD:README.md",
            "HEAD:packing-history.jsonl", "HEAD:site/index.html"]
    return subprocess.check_output(["git", "rev-parse", *refs], text=True).splitlines() == [
        "1b39596aeb0fd1685f2cb40802241ac2c66ffb2a",
        "c995f60ce31c214a4cb3c2f7451cdb83efddf54a",
        "c5e72be662f4ad5b1e1c5375c02031e0d9ec6e72",
        "b8264527abc81abb9ea88e37a5fd5e7564ca4a94",
        "713778b4025ac5c3a92fe12a3a954c1c48271017",
    ]


if __name__ == "__main__":
    author = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]["user"]["login"]
    # Compare the merge tree to the base. Count renames as deletion plus addition.
    changed = subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames",
                                       "--diff-filter=d", "HEAD^1", "HEAD"])
    reason = merge_error({os.fsdecode(p) for p in changed.split(b"\0") if p}, author)
    if reason and author == "gnikylime":
        all_changes = subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames",
                                               "HEAD^1", "HEAD"])
        if historical_import({os.fsdecode(p) for p in all_changes.split(b"\0") if p}, author):
            print("Verified the pinned, one-time import of PRs 11–35.")
            sys.exit(0)
    if reason:
        print(f"::error::{reason} {HELP} {DIRECTIONS}")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(f"{reason}\n\n{HELP}\n\n[Submission instructions]({DIRECTIONS})", file=summary)
        sys.exit(1)
