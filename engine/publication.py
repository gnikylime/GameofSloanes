"""After Pages succeeds, thank and close unchanged inputs for merged bot drafts."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

REPO = "gnikylime/GameofSloanes"
SITE = "https://gnikylime.github.io/GameofSloanes/"
BOT = "github-actions[bot]"


def digest(body):
    return hashlib.sha256((body or "").encode()).hexdigest()


def api(route, **fields):
    args = ["gh", "api", f"repos/{REPO}/{route}"]
    listing = "?" in route
    if fields:
        args += ["--method", "PATCH" if "state" in fields else "POST"]
        for key, value in fields.items():
            args.extend(["-f", f"{key}={value}"])
    elif listing:
        args.extend(["--paginate", "--slurp"])
    result = json.loads(subprocess.check_output(args, text=True))
    if listing:
        return [entry for page in result for entry in page]
    return result


def unchanged(pr, receipt):
    return (pr["state"] == "open" and pr["base"]["ref"] == "main"
            and pr["head"]["sha"] == receipt["sha"]
            and digest(pr["body"]) == receipt["description"])


def finish(receipt):
    number, branch = receipt["number"], receipt["branch"]
    if type(number) is not int or not re.fullmatch(f"packing/submission-{number}-[0-9]+-[0-9]+", branch):
        raise ValueError("Invalid publication receipt")
    owner = REPO.split("/")[0]
    drafts = api(f"pulls?state=closed&base=main&head={owner}:{branch}&per_page=100")
    merged = [p for p in drafts if p["merged_at"] and p["user"]["login"] == BOT
              and p["head"]["ref"] == branch and p["head"]["repo"]
              and p["head"]["repo"]["full_name"] == REPO
              and (p["body"] or "").startswith(f"Source #{number} at {receipt['sha']}.")]
    if len(merged) != 1:
        print(f"Check the merged draft for #{number} manually.")
        return
    draft = merged[0]["number"]
    route = f"pulls/{number}"
    comments = f"issues/{number}/comments"
    marker = f"<!-- packing-published-{draft} -->"
    posted = any(c["user"]["login"] == BOT and marker in c["body"]
                 for c in api(comments + "?per_page=100"))
    if not unchanged(api(route), receipt):
        print(f"Leaving changed or closed submission #{number} alone.")
        return
    if not posted:
        api(comments, body=f"Congratulations! Your contribution is now on the [Game of Sloanes leaderboard]({SITE}) "
            f"through #{draft}. Thank you for contributing! The red audit on this submission is expected. "
            f"We close the original upload without merging it because the records were published separately.\n\n{marker}")
    # Recheck after commenting in case the contributor pushed a revision.
    if unchanged(api(route), receipt):
        api(route, state="closed")


def main():
    receipts = {}
    for line in Path("packing-history.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row.get("publication") and row["status"] == "submitted":
            receipt = row["publication"]
            if Path("CurrentBestPackings", row["file"]).is_file():
                receipts[receipt["number"]] = receipt
    if not receipts:
        return
    # Reconcile on every deployment in case a queued deployment was superseded.
    for pr in api("pulls?state=open&base=main&per_page=100"):
        receipt = receipts.get(pr["number"])
        if receipt and unchanged(pr, receipt):
            finish(receipt)


if __name__ == "__main__":
    main()
