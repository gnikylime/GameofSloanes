"""Public intake WSGI app. Keep the private spool outside the checkout."""
import argparse
import json
import re
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from wsgiref.simple_server import make_server

from packings import NAME, STEP, evaluate, read
from update_board import check, validate

ROOT = Path(__file__).resolve().parents[1]
LIMIT = 2_000_000


def unpack(data, tmp):
    if not isinstance(data, dict) or set(data) != {"file", "coordinates", "claim", "paper", "github"}:
        raise ValueError("Invalid submission fields")
    if not all(isinstance(v, str) for v in data.values()):
        raise ValueError("Fields must be text")
    name = data["file"]
    match = re.fullmatch(NAME, name)
    if not match or len(name) > 40:
        raise ValueError("Expected a filename such as 3x8_ABC.txt with 3–5 letters.")
    d, n = map(int, match.group(1, 2))
    if n > 512 or d*n > 50000:
        raise ValueError("This size needs manual review.")
    if any(len(data[k]) > 512 for k in ("paper", "github", "claim")):
        raise ValueError("Metadata too long")
    validate(data["claim"], data["paper"], data["github"])
    path = Path(tmp) / name
    path.write_text(data["coordinates"], encoding="utf-8")
    return path


def assess(data, scores):
    with tempfile.TemporaryDirectory() as tmp:
        x, _, _ = read(unpack(data, tmp))
    rows = []
    for key, _, mu, status in evaluate(x, scores):
        old = scores.get(key)
        if old is not None and abs(old - mu - STEP) < 1e-14:
            raise ValueError("This comparison needs a higher precision review.")
        rows.append(dict(size="%d × %d" % key, candidate=float(mu), current=old, status=status))
    return rows


def application(root, spool):
    scores = check(root)
    spool = Path(spool).resolve()
    if spool.is_relative_to(root.resolve()):
        raise ValueError("Choose a private review folder outside the repository")
    spool.mkdir(mode=0o700, parents=True, exist_ok=True)
    page = (ROOT / "engine" / "submit.html").read_bytes()

    def app(env, start):
        def send(status, payload):
            raw = isinstance(payload, bytes)
            body = payload if raw else json.dumps(payload).encode()
            start(status, [("Content-Type", ("text/html" if raw else "application/json") + "; charset=utf-8"),
                           ("Cache-Control", "no-store"), ("X-Content-Type-Options", "nosniff"),
                           ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'")])
            return [body]
        action = env["PATH_INFO"]
        if action == "/" and env["REQUEST_METHOD"] == "GET":
            return send("200 OK", page)
        if action not in ("/check", "/submit") or env["REQUEST_METHOD"] != "POST":
            return send("404 Not Found", {"error": "Unknown request"})
        try:
            if env.get("CONTENT_TYPE", "").split(";")[0] != "application/json":
                raise ValueError("Expected JSON")
            length = int(env.get("CONTENT_LENGTH") or 0)
            if not 0 < length <= LIMIT:
                raise ValueError("The encoded submission must fit within 2 MB.")
            data = json.loads(env["wsgi.input"].read(length))
            rows = assess(data, scores)
            result = {"rows": rows}
            if action == "/submit":
                if rows[0]["status"] != "submitted":
                    raise ValueError("No improvement at the submitted size.")
                ticket = secrets.token_hex(12)
                with tempfile.NamedTemporaryFile(dir=spool, delete=False) as f:
                    f.write(json.dumps(data, ensure_ascii=False).encode())
                Path(f.name).replace(spool / (ticket + ".json"))
                result["ticket"] = ticket
            return send("200 OK", result)
        except (UnicodeError, RecursionError, json.JSONDecodeError):
            return send("400 Bad Request", {"error": "Invalid text or JSON"})
        except ValueError as exc:
            return send("400 Bad Request", {"error": str(exc)})
    return app


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--spool", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--port", type=int, default=8080)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--preview", type=Path)
    mode.add_argument("--pr", action="store_true")
    args = parser.parse_args()
    if args.review and (args.preview or args.pr):
        data = json.loads(args.review.read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = unpack(data, tmp)
            action = ["--pr"] if args.pr else ["--preview", str(args.preview)]
            subprocess.run([sys.executable, str(ROOT/"engine/update_board.py"), str(path),
                            "--claim", data["claim"], "--github", data["github"],
                            "--paper", data["paper"], *action], check=True)
    elif args.spool and not (args.review or args.preview or args.pr):
        with make_server("127.0.0.1", args.port, application(ROOT, args.spool)) as server:
            server.serve_forever()
    else:
        parser.error("Choose --spool DIR or --review FILE with --preview DIR or --pr")
