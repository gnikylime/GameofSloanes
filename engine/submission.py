"""Process a coordinate-only PR using trusted base code. Never check out the fork."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

from creator_notes import CreditConflict, add_credit, parse_note, review_credit
from publication import digest
from submission_guard import HELP, DIRECTIONS
from intake import LIMIT, unpack
from packings import evaluate, read
from update_board import check, update, REPO

ROOT = Path(__file__).resolve().parents[1]


def gh(*args):
    return subprocess.check_output(["gh", *args], text=True).strip()


def api(route):
    return json.loads(gh("api", f"repos/{REPO}/{route}"))


def metadata(body):
    result = {}
    if re.search(r"^\s*Website\s*:", body or "", re.I | re.M):
        raise ValueError("Use the GitHub/minmaxarena.com field instead of Website.")
    for field in ("Claim", "Paper", "GitHub"):
        label = r"GitHub(?:/minmaxarena\.com)?" if field == "GitHub" else field
        matches = re.findall(rf"^{label}:[ \t]*([^\r\n]*)", body or "", re.M | re.I)
        if len(matches) > 1:
            raise ValueError(f"Duplicate {field} field")
        if not matches:
            raise ValueError(f"Missing {field} field. Copy the submission template and leave unused links blank.")
        result[field.lower()] = matches[0].strip()
    if not result["claim"]:
        raise ValueError("Choose ordinary, conjectural, proposed or proven for Claim.")
    result["note"] = parse_note(body)
    return result


def prepare(root, pr, files, get_blob, publication=None):
    if len(files) != pr["changed_files"] or not 1 <= len(files) <= 10:
        raise ValueError("Submit 1–10 new text files per request.")
    options = metadata(pr["body"])
    note = options.pop("note")
    if len(files) > 1 and options["claim"] != "ordinary":
        raise ValueError("Submit each optimality claim separately.")
    report = ["|Packing|Old|Candidate|Result|", "|---|---:|---:|---|"]
    wins = []
    with tempfile.TemporaryDirectory() as tmp:
        inputs = {}
        for item in files:
            path = Path(item["filename"])
            if (item["status"] != "added" or path.parent != Path("SubmittedPackings")
                    or not re.fullmatch("[0-9a-f]{40}", item["sha"])
                    or item["additions"] > 100001):
                raise ValueError("Only new packing files in SubmittedPackings are allowed.")
            blob = get_blob(item["sha"])
            if blob["size"] > LIMIT or blob["encoding"] != "base64":
                raise ValueError("Invalid or oversized file.")
            coordinates = base64.b64decode(blob["content"]).decode("utf-8-sig")
            source = unpack(dict(file=path.name, coordinates=coordinates, **options), tmp)
            x, _creator, _err = read(source)
            size = x.shape
            if size in inputs:
                raise ValueError("Submit one packing per size.")
            inputs[size] = (x, source)
        # Resolve labels against the original table, before any winning row is added.
        credits = {}
        for x, source in inputs.values():
            label = source.stem.split("_")[1]
            credits[label] = review_credit(root, label, note, (pr.get("user") or {}).get("id"))
        # Larger submissions can improve the baseline for smaller ones.
        for size in sorted(inputs, reverse=True):
            x, source = inputs[size]
            scores = check(root)
            for key, _, value, status in evaluate(x, scores):
                old = f"{scores[key]:.14g}" if key in scores else "—"
                report.append(f"|{key[0]}×{key[1]} ({source.name})|{old}|{value:.14g}|{status}|")
            label = source.stem.split("_")[1]
            owner, _ = credits[label]
            receipt = dict(publication, creator_account_id=owner) if publication else None
            changes = update(root, source, options["claim"], options["paper"], options["github"],
                             publication=receipt)
            wins.extend(changes)
    for label in sorted({win["creator"] for win in wins}):
        warning = credits[label][1]
        if warning:
            report.append(f"\n**Attribution review required.** {warning}")
    if note and wins:
        labels = {win["creator"] for win in wins if win["status"] == "submitted"}
        if len(labels) != 1:
            raise ValueError("Use separate requests for different creator labels when adding a note")
        readme = root / "README.md"
        readme.write_text(add_credit(readme.read_text(), labels.pop(), note))
    report.append(f"\nClaim on submitted packing: {options['claim']}. Verify supporting work before accepting a record.")
    if not wins:
        report.append("No automatic update. Unlisted sizes need maintainer review.")
    check(root)
    return wins, "\n".join(report)


def main():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    num = int(event["number"])
    pr = event["pull_request"]
    head = pr["head"]["sha"]
    if pr["base"]["repo"]["full_name"] != REPO or pr["base"]["ref"] != "main":
        raise RuntimeError("Unexpected target")
    files = api(f"pulls/{num}/files?per_page=100")
    inbox = [f for f in files if f["filename"].startswith("SubmittedPackings/")]
    if len(files) == pr["changed_files"] and all(f["status"] == "removed" for f in inbox):
        return  # Maintainer cleanup has no candidates.
    if api(f"pulls/{num}")["head"]["sha"] != head:
        raise RuntimeError("Submission changed. Use the latest run.")
    guidance = ("Do not merge this input PR. The audit blocks direct uploads by design. "
                "Only a separate, reviewed leaderboard update can be merged.")
    branch = f"packing/submission-{num}-{os.environ['GITHUB_RUN_ID']}-{os.environ['GITHUB_RUN_ATTEMPT']}"
    receipt = dict(number=num, sha=head, description=digest(pr["body"]), branch=branch)
    try:
        wins, report = prepare(ROOT, pr, files, lambda sha: api(f"git/blobs/{sha}"), receipt)
    except ValueError as exc:
        # Never interpolate contributor text into shell commands or comments.
        message = str(exc) if isinstance(exc, CreditConflict) else re.sub(r"[^a-zA-Z0-9 .,():_×–-]", "", str(exc))[:180]
        gh("pr", "comment", str(num), "--repo", REPO, "--body", "Packing check failed. " + message
           + f"\n\n{HELP} [Submission instructions]({DIRECTIONS})"
           + "\n\nCorrect the description or push corrected files to this branch to retry. " + guidance)
        raise
    Path(os.environ["GITHUB_STEP_SUMMARY"]).write_text(report)
    if not wins:
        gh("pr", "comment", str(num), "--repo", REPO, "--body",
           report + "\n\n" + guidance + " Close this PR or push a revised packing to retry.")
        return
    current = api(f"pulls/{num}")
    if current["state"] != "open" or current["head"]["sha"] != head or current["body"] != pr["body"]:
        raise RuntimeError("Submission changed during review.")
    title = f"Update packing records from #{num}"
    def git(*args):
        return subprocess.check_output(["git", *args], text=True).strip()
    if api("commits/main")["sha"] != git("rev-parse", "HEAD"):
        raise RuntimeError("Leaderboard changed. Rerun against current main.")
    git("switch", "-c", branch)
    git("add", "-A", "--", "README.md", "CurrentBestPackings", "packing-history.jsonl")
    git("diff", "--cached", "--check")
    git("-c", "user.name=github-actions[bot]", "-c",
        "user.email=41898282+github-actions[bot]@users.noreply.github.com", "commit", "-m", title)
    git("push", "origin", "HEAD:refs/heads/" + branch)
    url = gh("pr", "create", "--repo", REPO, "--draft", "--base", "main", "--head", branch,
             "--title", title, "--body", f"Source #{num} at {head}. Review only the latest proposal.\n\n"
             f"@gnikylime Please review this proposed leaderboard update.\n\n{report}")
    gh("pr", "comment", str(num), "--repo", REPO, "--body",
       f"Packing improved. Review the generated draft {url}. {guidance} After publication, the bot will thank you and close this PR automatically if it is unchanged.\n\n{report}")


if __name__ == "__main__":
    main()
