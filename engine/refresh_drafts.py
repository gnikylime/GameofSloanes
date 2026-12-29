"""Recalculate bot proposals on main. Never check out a contributor or draft branch."""
import json
from pathlib import Path
import re
import subprocess
import tempfile

from publication import BOT, api, unchanged
from submission import REPO, prepare

BOT_EMAIL = "41898282+github-actions[bot]@users.noreply.github.com"


def git(*args, cwd=None):
    return subprocess.check_output(["git", *args], cwd=cwd, text=True).strip()


def identify(pr):
    head = pr["head"]
    if (pr["user"]["login"] != BOT or pr["base"]["ref"] != "main"
            or not head["repo"] or head["repo"]["full_name"] != REPO):
        return None
    match = re.fullmatch(r"packing/submission-([1-9][0-9]*)-[0-9]+-[0-9]+", head["ref"])
    if match:
        return int(match[1])


def refresh(pr, base):
    number = identify(pr)
    if not number:
        return
    branch, tip = pr["head"]["ref"], pr["head"]["sha"]
    draft = pr["number"]
    # Read only the generated branch's metadata. Never run files from its tree.
    git("fetch", "--no-tags", "origin", "refs/heads/" + branch)
    if git("rev-parse", "FETCH_HEAD") != tip:
        return
    common = git("merge-base", base, tip)
    if common == base:
        return
    paths = git("diff", "--no-renames", "--name-only", common, tip).splitlines()
    if any(p not in ("README.md", "packing-history.jsonl")
           and not p.startswith("CurrentBestPackings/") for p in paths):
        raise ValueError("Unexpected files on generated branch")
    history = git("show", tip + ":packing-history.jsonl")
    receipts = [json.loads(line).get("publication", {}) for line in history.splitlines()]
    matches = [r for r in receipts if r.get("branch") == branch and r.get("number") == number]
    if not matches or any(r != matches[0] for r in matches):
        raise ValueError("Missing or inconsistent submission metadata")
    receipt = matches[0]
    prefix = f"Source #{number} at {receipt['sha']}. "
    if not (pr["body"] or "").startswith(prefix):
        raise ValueError("Draft source has changed")
    route = f"pulls/{number}"
    source = api(route)
    if not unchanged(source, receipt):
        print(f"Skipping #{draft} because its input changed or closed.")
        return
    files = api(route + "/files?per_page=100")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "board"
        git("worktree", "add", "--detach", str(root), base)
        try:
            wins, report = prepare(root, source, files, lambda sha: api(f"git/blobs/{sha}"), receipt)
            if wins:
                git("add", "-A", "--", "README.md", "CurrentBestPackings",
                    "packing-history.jsonl", cwd=root)
                git("diff", "--cached", "--check", cwd=root)
                tree = git("write-tree", cwd=root)
        finally:
            git("worktree", "remove", "--force", str(root))
    latest = api(f"pulls/{draft}")
    if (latest["state"] != "open" or latest["head"]["sha"] != tip
            or latest["body"] != pr["body"] or identify(latest) != number
            or not unchanged(api(route), receipt) or api("commits/main")["sha"] != base):
        print(f"Skipping #{draft} because the review or baseline changed.")
        return
    header = prefix + f"Recalculated against {base}.\n\n"
    if not wins:
        api(f"pulls/{draft}", state="closed", body=header +
            "No improvements remain. The original submission stays open.\n\n" + report)
        return
    # Both parents preserve the proposal's history and satisfy strict up-to-date checks.
    commit = git("-c", "user.name=github-actions[bot]", "-c", "user.email=" + BOT_EMAIL,
                 "commit-tree", tree, "-p", tip, "-p", base, "-m", f"Recalculate submission #{number}")
    git("push", "origin", commit + ":refs/heads/" + branch)
    api(f"pulls/{draft}", body=header +
        "@gnikylime Please review this proposed leaderboard update.\n\n" + report)


def main():
    base = git("rev-parse", "HEAD")
    failed = []
    for pr in api("pulls?state=open&base=main&per_page=100"):
        try:
            refresh(pr, base)
        except (ValueError, KeyError, subprocess.CalledProcessError, OSError) as exc:
            failed.append(pr["number"])
            print(f"::warning::Review draft #{pr['number']} manually ({type(exc).__name__}).")
    if failed:
        raise SystemExit(f"Could not refresh drafts {failed}")


if __name__ == "__main__":
    main()
