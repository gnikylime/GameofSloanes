"""Build a standalone GitHub Pages tree from the audited checkout."""
import html
import json
from pathlib import Path
import re
import shutil
import sys

from creator_notes import render_credits
from update_board import check


def references(readme, page, rows):
    papers = readme.split("<h3>Papers</h3>")[1]
    entries = dict(re.findall(r"^\[([A-Za-z0-9+.]+)\] (.+)$", papers, re.M))
    review = entries.pop("JKM19")
    urls = {}
    def entry(key, body):
        body = body.replace('href="site/papers/', 'href="papers/')
        body = body.replace("</br>", "").replace("</i></i>", "</i>")
        body = body.replace("$p$", "<i>p</i>").replace("$3$", "3")
        for url in re.findall(r'href="([^"]+)"', body):
            urls[url.replace("http://", "https://")] = key
        return f'<div class="reference" id="ref-{key}"><strong>[{key}]</strong><div>{body}</div></div>'
    related = papers.split("<h4>Related repositories</h4>", 1)[1].split(
        "<h4>Further Literature and Websites</h4>", 1)[0].strip()
    content = [entry("JKM19", review), "<h3>Related repositories</h3>",
               related, "<h3>Further literature and websites</h3>"]
    content.extend(entry(key, body) for key, body in entries.items())
    def add_paper(url):
        if url not in urls:
            key = f"Paper-{len(urls)+1}"
            safe = html.escape(url)
            content.append(entry(key, f'<a href="{safe}">{safe}</a>'))
        return "#ref-" + urls[url]
    for url in re.findall(r'<p><a href="(https://[^"]+)">', papers):
        add_paper(url)
    for row in rows:
        row["links"] = [url if url.startswith(("https://github.com/", "https://minmaxarena.com/")) else add_paper(url)
                        for url in row["links"]]
    page = re.sub(r'\[([A-Za-z0-9+.]+)\]', r'<a href="#ref-\1">[\1]</a>', page)
    return page.replace("<!-- bibliography -->", "\n".join(content))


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
    page = out / "index.html"
    page.write_text(render_credits(readme, references(readme, page.read_text(), rows)))
    (out / "records.json").write_text(json.dumps(rows, ensure_ascii=False))
    (out / ".nojekyll").touch()


if __name__ == "__main__":
    build(Path(__file__).resolve().parents[1], Path(sys.argv[1]))
