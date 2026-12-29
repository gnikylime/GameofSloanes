"""Preview one packing submission against a fresh copy of the board."""
import argparse
import csv
import datetime
import html
import json
from pathlib import Path
import re
import shutil
import tempfile

import numpy as np
from packings import audit, evaluate, read, STEP

REPO = "gnikylime/GameofSloanes"
SYMBOL = {"ordinary": "", "conjectural": "&#9651;", "proposed": "&#9671;", "proven": "&#9675;"}
PAPERS = "<h3>Papers</h3>"


def validate(claim, paper, code):
    if claim not in SYMBOL or (claim != "ordinary" and not paper):
        raise ValueError("An optimality claim requires a supporting paper")
    if paper and not re.fullmatch(
        r"https://(?:arxiv\.org/abs/(?:[0-9]{4}\.[0-9]{4,5}|[a-z-]+/[0-9]{7})(?:v[0-9]+)?"
        r"|zenodo\.org/records/[1-9][0-9]*/?|doi\.org/10\.[0-9]{4,9}/[A-Za-z0-9._()/:-]+)", paper
    ):
        raise ValueError("Use an HTTPS arXiv abstract, DOI or Zenodo record link")
    arena = r"https://minmaxarena\.com/en/problems/complex-projective-packing(?:/p61-d[1-9][0-9]*-n[1-9][0-9]*-v[1-9][0-9]*)?/?"
    if code and not re.fullmatch(arena, code) and not re.fullmatch(r"https://github\.com/[\w-]+/[\w.-]+/?", code, re.ASCII):
        raise ValueError("Use an HTTPS GitHub repository or MinMax Arena complex packing link")


def check(root):
    with tempfile.TemporaryDirectory() as tmp:
        report = Path(tmp) / "audit.csv"
        scores = audit(root, report)
        with report.open() as stream:
            for row in csv.DictReader(stream):
                if row["match"] != "True" or float(row["max_norm_error"]) > 1e-8:
                    raise ValueError(f"Audit failed for {row['file']}")
    return scores


def replace_row(text, d, n, score, creator, filename, notes):
    pattern = (rf"(<tr><td>{d}</td><td>{n}</td><td>)[0-9.]+"
               r"(</td><td>[0-9.]+</td><td>)[^<]+</td><td>"
               r'<a href="CurrentBestPackings/([^"]+)">File</a></td><td>.*?</td></tr>')
    matches = list(re.finditer(pattern, text))
    if len(matches) != 1:
        raise ValueError(f"Unexpected table format for {d}x{n}")
    m = matches[0]
    row = (f"{m[1]}{score:.8f}{m[2]}{creator}</td><td>"
           f'<a href="CurrentBestPackings/{filename}">File</a></td><td>{notes}</td></tr>')
    return text[:m.start()] + row + text[m.end():], m[3]


def update(root, source, claim="ordinary", paper="", code="", *, publication=None):
    """Only call on an isolated copy. Failures may leave a partial preview."""
    validate(claim, paper, code)
    x, creator, _ = read(source)
    scores = check(root)
    changes = []
    readme = root / "README.md"
    text = readme.read_text()
    folder = root / "CurrentBestPackings"
    for (d, n), ids, score, status in evaluate(x, scores):
        if status == "missing record":
            print(f"{d}x{n} has no current record. Review separately.")
            break
        if abs(scores[d, n] - score - STEP) < 1e-14:
            raise ValueError(f"Manual precision check needed for {d}x{n}")
        if status == "stop":
            print(f"{d}x{n} does not improve the record by 1e-8.")
            break
        name = f"{d}x{n}_{creator}.txt"
        auto = status == "AUTO"
        display_creator = "AUTO" if auto else creator
        notes = [] if auto else [SYMBOL[claim]]
        for link, label in [(paper, "Source paper" if auto else "Paper"), (code, "minmaxarena.com" if code.startswith("https://minmaxarena.com/") else "GitHub")]:
            if link:
                notes.append(f'<a href="{html.escape(link)}">{label}</a>')
        text, old = replace_row(text, d, n, score, display_creator, name, " ".join(filter(None, notes)))
        y = x[ids]
        (folder / old).unlink()
        np.savetxt(folder / name, np.r_[y.real.ravel(), y.imag.ravel()], fmt="%.17g")
        changes.append(dict(file=name, replaced=old, previous=float(scores[d,n]),
                            coherence=float(score), creator=creator, status=status,
                            parent=changes[-1]["file"] if auto else None,
                            retained=[i+1 for i in ids], source=source.name,
                            claim="ordinary" if auto else claim, paper=paper, github=code))
    if not changes:
        return []
    if paper and paper not in text.split(PAPERS)[-1]:
        if text.count(PAPERS) != 1:
            raise ValueError("Missing or ambiguous Papers heading")
        citation = f'<p><a href="{paper}">{paper}</a></p>'
        text = text.replace(PAPERS, PAPERS + "\n" + citation)
    text, count = re.subn(r"Last updated: \d{4}-\d\d-\d\d",
                          f"Last updated: {datetime.date.today()}", text)
    if count != 1:
        raise ValueError("Check the leaderboard date")
    readme.write_text(text)
    with (root / "packing-history.jsonl").open("a") as stream:
        for change in changes:
            if publication and change["status"] == "submitted":
                change["publication"] = publication
            print(json.dumps(change, sort_keys=True), file=stream)
    check(root)
    return changes


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("file", type=Path)
    p.add_argument("--claim", choices=SYMBOL, default="ordinary")
    p.add_argument("--paper", default="")
    p.add_argument("--github", default="")
    p.add_argument("--preview", type=Path, required=True, help="New directory for review")
    a = p.parse_args()
    root = a.preview
    root.mkdir()
    repo = Path(__file__).resolve().parents[1]
    shutil.copytree(repo / "CurrentBestPackings", root / "CurrentBestPackings")
    for name in ("README.md", "packing-history.jsonl"):
        if (repo / name).exists():
            shutil.copy(repo / name, root)
    changes = update(root, a.file, a.claim, a.paper, a.github)
    if changes:
        print("\n".join(
            f"- {c['file']} ({c['status']}): {c['previous']:.14g} → {c['coherence']:.14g}"
            for c in changes))
        print(f"\nClaim for submitted size only: {a.claim}. Review supporting evidence before merge.")


if __name__ == "__main__":
    main()
