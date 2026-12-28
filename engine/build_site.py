"""Build a standalone GitHub Pages tree from the audited checkout."""
import html
import json
from pathlib import Path
import re
import shutil
import sys

from update_board import check


def build(root, out):
    scores = check(root)
    readme = (root / "README.md").read_text()
    rows = []
    for line in readme.splitlines():
        if not line.startswith("<tr><td>"):
            continue
        d, n, _, bound, creator, link, notes = re.findall(r"<td>(.*?)</td>", line)
        d, n = int(d), int(n)
        path = re.search(r'href="([^"]+)"', link)[1]
        links = re.findall(r'href="(https://[^"]+)"', notes)
        note = html.unescape(re.sub("<[^>]+>", "", notes))
        rows.append(dict(d=d, n=n, mu=scores[d,n], bound=bound, creator=creator,
                         path=path, notes=note, links=links))
    if len(rows) != len(scores):
        raise ValueError("Incomplete table")
    shutil.copytree(root / "site", out)
    shutil.copytree(root / "CurrentBestPackings", out / "CurrentBestPackings")
    (out / "records.json").write_text(json.dumps(rows, ensure_ascii=False))
    (out / ".nojekyll").touch()


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1], Path(sys.argv[1]))
