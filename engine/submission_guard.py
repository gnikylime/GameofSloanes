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


if __name__ == "__main__":
    author = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())["pull_request"]["user"]["login"]
    # Compare the merge tree to the base. Count renames as deletion plus addition.
    changed = subprocess.check_output(["git", "diff", "--name-only", "-z", "--no-renames",
                                       "--diff-filter=d", "HEAD^1", "HEAD"])
    reason = merge_error({os.fsdecode(p) for p in changed.split(b"\0") if p}, author)
    if reason:
        print(f"::error::{reason} {HELP} {DIRECTIONS}")
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as summary:
            print(f"{reason}\n\n{HELP}\n\n[Submission instructions]({DIRECTIONS})", file=summary)
        sys.exit(1)
