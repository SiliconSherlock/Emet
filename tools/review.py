#!/usr/bin/env python3
"""A local page for reviewing and correcting the content.

    python3 tools/review.py            then open http://127.0.0.1:8770/

It shows each claim with its passages in Hebrew and English, and saves what the
reviewer changes straight into data/claims.json: passages marked verified (with
the source they were checked against), passages added, removed or corrected,
wording, patterns, source-check labels, new claims, lines, and claims retired.
Every save is checked by the same rules as the site build, and refused if it
breaks one. It can also download verse text, rebuild the book and the website,
run the tests, and show the rebuilt website under /site/.
Reviewer's notes go to data/review-notes.json, which the site and book never show
(it is still a file in the repository).

It is NOT part of the website and is never copied into docs/. It has no
sign-in: anyone who can reach it can change the content. So it listens only on
this computer (127.0.0.1) unless you pass --host, and you should only do that
on a network you trust. Python standard library only.
"""

import argparse
import json
import re
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.dont_write_bytecode = True

import build  # noqa: E402  (the site builder: its checks and helpers)
sys.path.insert(0, str(ROOT / "tools"))
import fetch_texts  # noqa: E402  (downloads verse text)

UI = ROOT / "tools" / "review"
FILES = {"/": ("index.html", "text/html"), "/review.js": ("review.js", "text/javascript"),
         "/review.css": ("review.css", "text/css")}
SITE = ROOT / "docs"  # the rebuilt website, shown under /site/ so a claim can be seen as published
SITE_CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; frame-src 'self'; "
            "base-uri 'none'; form-action 'self'")
SITE_KINDS = {".html": "text/html", ".css": "text/css", ".js": "text/javascript", ".pdf": "application/pdf",
              ".json": "application/json", ".svg": "image/svg+xml", ".png": "image/png", ".ico": "image/x-icon",
              ".txt": "text/plain"}
NEW = "new"  # the address of a claim that has no number yet
BUSY = threading.Lock()  # one download, rebuild or save at a time
DEFAULT_CLAIMS = build.DATA / "claims.json"
CLAIMS = DEFAULT_CLAIMS
# The page may load only its own files and talk only to this server.
CSP = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'"
LINE_ROW = re.compile(r'\{\s*"id": "(L-\d\d)",\s*"claims": \[([^\]]*)\]\s*\}')


# ---------------------------------------------------------------- files

def read_doc():
    return json.loads(CLAIMS.read_text("utf-8"))


def write_doc(doc):
    text = json.dumps(doc, ensure_ascii=False, indent=2) + "\n"
    # keep each line on one row, as in the file
    text = LINE_ROW.sub(lambda m: '{ "id": "%s", "claims": [%s] }'
                        % (m[1], ", ".join(x.strip() for x in m[2].split(","))), text)
    CLAIMS.write_text(text, "utf-8")


def notes_path():
    return CLAIMS.with_name("review-notes.json")


def read_notes():
    return json.loads(notes_path().read_text("utf-8")) if notes_path().exists() else {}


def write_notes(notes):
    notes_path().write_text(json.dumps(notes, ensure_ascii=False, indent=2, sort_keys=True) + "\n", "utf-8")


def texts():
    return build.load("texts/tanakh.json"), build.load("texts/kjv.json")


# ---------------------------------------------------------------- edits

def clean_claim(old, new):
    """The edited claim with only the fields a claim may have, in the file's usual order."""
    claim = {"id": old["id"]}
    if new.get("retired"):
        claim["retired"] = True
    claim["claim"] = " ".join(str(new.get("claim", "")).split())
    claim["topic"] = new.get("topic")
    claim["cited"] = [str(c).strip() for c in new.get("cited", []) if str(c).strip()]
    if new.get("flags"):
        claim["flags"] = new["flags"]
    patterns = [{"kind": t.get("kind"), "see": str(t.get("see", "")).strip()} for t in new.get("patterns", [])]
    if patterns:
        claim["patterns"] = patterns
    claim["passages"] = []
    for p in new.get("passages", []):
        q = {"book": str(p.get("book", "")).strip(), "ref": str(p.get("ref", "")).strip(), "role": p.get("role")}
        if str(p.get("kjv") or "").strip():
            q["kjv"] = str(p["kjv"]).strip()
        q["verified"] = bool(p.get("verified"))
        q["source"] = (str(p.get("source") or "").strip() or None) if q["verified"] else None
        claim["passages"].append(q)
    return claim


def apply_edit(doc, cid, new, tanakh, kjv):
    """(the new document, problems). Nothing is written; the document is unchanged if there are problems."""
    at = next((i for i, c in enumerate(doc["claims"]) if c["id"] == cid), None)
    if cid == NEW:  # a new claim takes the next number; numbers are never reused
        at = len(doc["claims"])
        claim = clean_claim({"id": next_id(doc)}, new)
    elif at is None:
        return doc, [f"{cid} is not a claim"]
    else:
        claim = clean_claim(doc["claims"][at], new)
    errors = []
    if not claim["claim"]:
        errors.append("The claim has no wording.")
    if not any(p["role"] != "cited" for p in claim["passages"]):
        errors.append("The claim needs at least one answering passage (context or another passage).")
    refs = [(p["book"], p["ref"]) for p in claim["passages"]]
    if len(set(refs)) != len(refs):
        errors.append("The same passage is listed twice.")
    errors.extend(f"{p['book']} {p['ref']} is marked verified but names no source."
                  for p in claim["passages"] if p["verified"] and not p["source"])
    changed = {**doc, "claims": doc["claims"][:at] + [claim] + doc["claims"][at + 1:]}
    if not errors:
        try:
            build.validate(changed, tanakh, kjv)
        except SystemExit as stop:  # the build's own message, one problem per line
            errors = [line.strip() for line in str(stop).splitlines()[1:]]
        except Exception as slip:  # noqa: BLE001 - a field missing or of the wrong kind
            errors = [f"Something in the claim cannot be read ({slip!r})."]
    return (doc, errors) if errors else (changed, [])


def next_id(doc):
    return "C-%03d" % (max((int(c["id"][2:]) for c in doc["claims"]), default=0) + 1)


def apply_lines(doc, lines):
    """(the new document, problems), as apply_edit, for the whole list of lines."""
    clean = []
    for n, line in enumerate(lines if isinstance(lines, list) else [], 1):
        ids = [str(i).strip().upper() for i in (line.get("claims") or []) if str(i).strip()]
        clean.append({"id": "L-%02d" % n, "claims": ids})
    changed = {**doc, "lines": clean}
    errors = build.validate_lines(changed)
    return (doc, errors) if errors else (changed, [])


def download_for(claim):
    """Download the chapters this claim uses that are not yet stored. A problem, or None."""
    try:
        tanakh, kjv = texts()
        need_t, need_k = fetch_texts.needed({"claims": [claim]})
    except SystemExit as stop:
        return str(stop)
    if all(str(ch) in tanakh.get(book, {}) for book, ch in need_t) and \
            all(str(ch) in kjv.get(book, {}) for book, ch in need_k):
        return None
    try:
        with BUSY:
            fetch_texts.main({"claims": [claim]})
    except SystemExit as stop:
        return str(stop)
    except Exception as slip:  # noqa: BLE001 - no connection, or no such chapter
        return f"The verse text could not be downloaded ({slip})."
    return None


# ---------------------------------------------------------------- what the page shows

def summary(doc):
    return [{"id": c["id"], "claim": c["claim"], "retired": bool(c.get("retired")),
             "passages": len(c["passages"]), "verified": sum(1 for p in c["passages"] if p["verified"])}
            for c in doc["claims"]]


def verses(ref, chapters, pick):
    try:
        found = build.verse_list(ref, chapters)
    except Exception:  # noqa: BLE001 - not downloaded, or not a reference
        return None
    many = len({c for c, _ in found}) > 1
    return [{"n": f"{c}:{v}" if many else str(v), **pick(c, v)} for c, v in found]


def claim_texts(claim, tanakh, kjv):
    """The words of a claim's passages and citations; None where there is no such verse."""
    passages = {}
    for p in claim["passages"]:
        book = tanakh.get(p["book"], {})
        passages[f"{p['book']} {p['ref']}"] = verses(
            p["ref"], {c: t["en"] for c, t in book.items()},
            lambda c, v, book=book: {"he": book[str(c)]["he"][v - 1], "en": book[str(c)]["en"][v - 1]})
    cited = {}
    for cite in claim["cited"]:
        m = build.CITE_RE.match(cite)
        chapters = kjv.get(m["book"], {}) if m else {}
        cited[cite] = verses(m["ref"], chapters, lambda c, v, ch=chapters: {"en": ch[str(c)][v - 1]}) if m else None
    return {"texts": passages, "cited": cited}


def claim_view(doc, cid, tanakh, kjv):
    claim = next(c for c in doc["claims"] if c["id"] == cid)
    return {"claim": claim, **claim_texts(claim, tanakh, kjv),
            "flagText": [build.FLAG_SHORT[f["kind"]] + ". " + build.flag_text(f) for f in claim.get("flags", [])],
            "lines": [line["id"] for line in doc.get("lines", []) if cid in line["claims"]],
            "note": read_notes().get(cid, "")}


def meta():
    return {"topics": build.TOPICS, "roles": build.ROLE_GROUP,
            "patterns": {k: v[0] for k, v in build.PATTERNS.items() if k not in ("mismatch", "nocite")},
            "flags": {k: {"label": build.FLAG_SHORT[k], "fields": sorted(v - {"kind"})}
                      for k, v in build.FLAG_FIELDS.items()},
            "ntBooks": [b for b in build.BOOK_ORDER if b in build.NT_BOOKS],
            "books": [b for b in build.BOOK_ORDER if b not in build.NT_BOOKS]}


# ---------------------------------------------------------------- the server

def may_change(headers):
    """Only this page may save. A page on another website cannot send this header to us:
    the browser asks our permission first, and we never give it."""
    return headers.get("X-Emet-Review") == "1" and \
        (headers.get("Content-Type") or "").split(";")[0].strip() == "application/json"


def run(*command):
    with BUSY:
        done = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, text=True, timeout=1800)
    return {"ok": done.returncode == 0, "output": (done.stdout + done.stderr).strip()[-4000:]}


def publish():
    """The book, then the website (which copies the book), then the tests. Stops at the first that fails."""
    output = []
    for name, command in (("Book", ["tools/build_book.py"]), ("Website", ["build.py"]),
                          ("Tests", ["-m", "unittest", "discover", "tests"])):
        done = run(*command)
        output.append(f"{name}: " + (done["output"].splitlines() or ["done"])[-1 if done["ok"] else 0])
        if not done["ok"]:
            return {"ok": False, "output": "\n".join(output[:-1] + [f"{name} FAILED:\n" + done["output"]])}
    return {"ok": True, "output": "\n".join(output) + "\nReady to commit."}


def site_file(path):
    """A file of the rebuilt website for /site/..., or None. Never a file outside docs/."""
    target = (SITE / path.lstrip("/")).resolve()
    if target.is_dir():
        target = target / "index.html"
    if SITE.resolve() not in target.parents or not target.is_file() or target.suffix not in SITE_KINDS:
        return None
    return target


class Review(BaseHTTPRequestHandler):
    server_version = "EmetReview"

    def send(self, status, body, kind="application/json", csp=CSP):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", kind + ("" if kind == "application/pdf" else "; charset=utf-8"))
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Content-Security-Policy", csp)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?")[0]
        claim = re.fullmatch(r"/api/claim/(C-\d{3})", path)
        if path in FILES:
            name, kind = FILES[path]
            self.send(200, (UI / name).read_bytes(), kind)
        elif path == "/api/claims":
            doc = read_doc()
            self.send(200, {"claims": summary(doc), "meta": meta(), "lines": doc.get("lines", [])})
        elif path == "/site" or path.startswith("/site/"):
            found = site_file(path[5:])
            if path == "/site" or (found and found.name == "index.html" and not path.endswith(("/", ".html"))):
                self.send_response(302)  # so that the page's own links resolve
                self.send_header("Location", path + "/")
                self.send_header("Content-Length", "0")
                return self.end_headers()
            if not found:
                return self.send(404, b"Not in the rebuilt website. Rebuild it first.", "text/plain")
            self.send(200, found.read_bytes(), SITE_KINDS[found.suffix], SITE_CSP)
        elif claim and any(c["id"] == claim[1] for c in read_doc()["claims"]):
            self.send(200, claim_view(read_doc(), claim[1], *texts()))
        else:
            self.send(404, {"errors": ["Not found."]})

    def do_POST(self):
        if not may_change(self.headers):
            return self.send(403, {"errors": ["Refused: the request did not come from the review page."]})
        size = int(self.headers.get("Content-Length") or 0)
        if size > 2_000_000:
            return self.send(413, {"errors": ["Too large."]})
        try:
            body = json.loads(self.rfile.read(size) or b"{}")
        except ValueError:
            return self.send(400, {"errors": ["The request could not be read."]})
        claim = re.fullmatch(r"/api/claim/(C-\d{3}|new)", self.path)
        if claim:
            before = read_doc()
            doc, errors = apply_edit(before, claim[1], body.get("claim") or {}, *texts())
            if errors:
                return self.send(400, {"errors": errors})
            cid = claim[1] if claim[1] != NEW else doc["claims"][-1]["id"]
            write_doc(doc)
            notes = read_notes()
            note = str(body.get("note") or "").strip()
            if note != notes.get(cid, ""):
                notes = {k: v for k, v in {**notes, cid: note}.items() if v}
                write_notes(notes)
            self.send(200, claim_view(doc, cid, *texts()))
        elif self.path == "/api/texts":  # the words of what is being typed, downloading them if need be
            try:
                draft = clean_claim({"id": "C-000"}, body.get("claim") or {})
            except Exception:  # noqa: BLE001
                return self.send(400, {"errors": ["The claim could not be read."]})
            readable = {**draft,
                        "passages": [p for p in draft["passages"] if build.REF_RE.match(p["ref"])
                                     and p["book"] in build.BOOK_ORDER],
                        "cited": [c for c in draft["cited"] if build.CITE_RE.match(c)
                                  and build.cite_book(c) in build.BOOK_ORDER]}
            problem = download_for(readable)
            self.send(200, {**claim_texts(draft, *texts()), "problem": problem})
        elif self.path == "/api/lines":
            doc, errors = apply_lines(read_doc(), body.get("lines"))
            if errors:
                return self.send(400, {"errors": errors})
            write_doc(doc)
            self.send(200, {"lines": doc["lines"]})
        elif self.path == "/api/fetch":
            self.send(200, run("tools/fetch_texts.py"))
        elif self.path in ("/api/build", "/api/publish"):
            if CLAIMS != DEFAULT_CLAIMS:
                return self.send(400, {"errors": ["Rebuilding works only on data/claims.json."]})
            self.send(200, run("build.py") if self.path == "/api/build" else publish())
        else:
            self.send(404, {"errors": ["Not found."]})

    def log_message(self, *args):  # keep the terminal quiet
        pass


def main():
    global CLAIMS
    parser = argparse.ArgumentParser(description="Review and correct the content on this computer.")
    parser.add_argument("--port", type=int, default=8770)
    parser.add_argument("--host", default="127.0.0.1",
                        help="address to listen on; anything but 127.0.0.1 lets other computers change the content")
    parser.add_argument("--claims", type=Path, default=DEFAULT_CLAIMS, help="a copy of claims.json to work on instead")
    args = parser.parse_args()
    CLAIMS = args.claims.resolve()
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print("WARNING: there is no sign-in. Anyone who can reach this address can change the content.")
    server = ThreadingHTTPServer((args.host, args.port), Review)
    print(f"Review page: http://{args.host}:{args.port}/   (Ctrl+C to stop)\nSaving to {CLAIMS}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()
