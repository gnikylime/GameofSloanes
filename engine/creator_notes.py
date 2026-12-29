"""Plain-text credits shared by the generated README and website."""
import html
import json
import re
import unicodedata


def parse_note(body):
    fields = re.findall(r"^[ \t]*Additional note:[ \t]*([^\r\n]*)", body or "", re.I | re.M)
    if len(fields) > 1:
        raise ValueError("Duplicate Additional note field")
    note = unicodedata.normalize("NFC", fields[0].strip()) if fields else ""
    if len(note) > 100:
        raise ValueError("Additional note must be at most 100 characters")
    if (any(unicodedata.category(c)[0] not in "LMNZ" and c not in ".,'’‘-–—&()+·/\u2010\u2011" for c in note)
            or "//" in note or re.search(r"\w\.([a-zA-Z]{2,})(?:\b|/)", note)):
        raise ValueError("Use plain text for Additional note without links or markup")
    return note


class CreditConflict(ValueError):
    """Only trusted published credits are quoted in the public response."""


def published_note(readme, label):
    # Older entries use hand-written HTML and may include reference links.
    shared = {"dgm": "Dustin G. Mixon", "ejk": "Emily J. King"}
    if label in shared and "dgm, ejk, and JJ:" in readme:
        return shared[label]
    legend = readme.split("<!-- creator credits -->")[0]
    entry = re.search(rf"<li> {re.escape(label)}: (.*?)</li>", legend)
    if not entry:
        return ""
    stored = re.search(r'<span data-creator="[A-Za-z]{3,5}">([^<]+)</span>', entry[1])
    if stored:
        return html.unescape(stored[1])
    text = re.split(r" · |<a ", entry[1])[0]
    return html.unescape(re.sub("<[^>]*>", "", text)).strip()


def check_credit(readme, label, note):
    if label.upper() in {"AUTO", "ETF", "MUB", "SIC", "LEV", "ORTH"}:
        raise ValueError(f"The creator label {label} is reserved. Choose another three-to-five-letter label.")
    existing = published_note(readme, label)
    if existing and note and existing.rstrip(".") != note.rstrip("."):
        raise CreditConflict(
            f"The creator label `{label}` is already associated with a different note, namely `{existing}`. "
            "Please choose another three-to-five-letter creator label or use the existing note."
        )
    return existing


def review_credit(root, label, note, user_id):
    """Return a maintainer warning, never reassign a label to a proxy."""
    readme = (root / "README.md").read_text()
    existing = check_credit(readme, label, note)
    used = bool(existing or f"<td>{label}</td>" in readme)
    history = root / "packing-history.jsonl"
    owner = None
    if history.exists():
        for line in history.read_text().splitlines():
            row = json.loads(line)
            if row.get("creator") == label and row.get("status") == "submitted":
                owner = row.get("publication", {}).get("creator_account_id")
                used = True
                break
    if not used:
        return user_id, ""
    warnings = []
    if note and not existing:
        warnings.append(f"Confirm the first public note for existing label `{label}` before merging.")
    if owner is not None and owner != user_id:
        warnings.append(f"Verify permission to submit on behalf of `{label}` before merging. The submitting account differs from the registered account.")
    return owner, " ".join(warnings)


def add_credit(readme, label, note):
    if check_credit(readme, label, note) or not note:
        return readme
    marker = "<!-- creator credits -->"
    if readme.count(marker) != 1:
        raise ValueError("Missing creator credits section")
    credit = f'<span data-creator="{label}">{html.escape(note)}</span>'
    return readme.replace(marker, f"<li> {label}: {credit}</li>\n              " + marker)


def render_credits(readme, page):
    for label, encoded in re.findall(r'<span data-creator="([A-Za-z]{3,5})">([^<]*)</span>', readme):
        text = html.escape(html.unescape(encoded))
        entry = re.search(rf"<dt>{label}</dt><dd>.*?</dd>", page)
        if entry:
            page = page[:entry.end()-5] + " · " + text + page[entry.end()-5:]
        else:
            marker = "<!-- creator credits -->"
            page = page.replace(marker, f"<dt>{label}</dt><dd>{text}</dd>\n" + marker)
    return page
