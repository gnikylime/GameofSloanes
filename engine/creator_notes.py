"""Plain-text credits shared by the generated README and website."""
import html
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


def add_credit(readme, label, note):
    """Preserve curated credits and source links, even when a label is reused."""
    marker = "<!-- creator credits -->"
    if readme.count(marker) != 1:
        raise ValueError("Missing creator credits section")
    before, after = readme.split(marker)
    entry = re.search(rf"<li> {re.escape(label)}: (.*?)</li>", before)
    credit = f'<span data-creator="{label}">{html.escape(note)}</span>'
    if entry:
        existing = html.unescape(re.sub("<[^>]*>", "", entry[1]))
        if any(part.strip().rstrip(".") == note.rstrip(".") for part in existing.split(" · ")):
            return readme
        before = before[:entry.end(1)] + " · " + credit + before[entry.end(1):]
    else:
        before += f"<li> {label}: {credit}</li>\n              "
    return before + marker + after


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
