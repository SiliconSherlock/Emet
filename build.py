#!/usr/bin/env python3
"""Build the Emet static website from the data files.

    python3 build.py

Reads   data/claims.json            the claims and the passages listed against them
        data/texts/tanakh.json      JPS 1917 English + Hebrew text (public domain)
        data/texts/kjv.json         King James Version text (public domain)
        site/style.css              the one stylesheet
        site/workbench.js           the front page's script (search, filters and reader)
        site/theme.js               the light/dark button on every page
Writes  docs/                       the finished website (GitHub Pages serves this folder)

Uses only the Python standard library and does not touch the network.

Every piece of text from the data files is HTML-escaped before it is written,
so nothing in the data can add markup or scripts to a page. When it finishes,
the build runs check_output() over everything it wrote and refuses to finish
if any page contains a script other than site/workbench.js and site/theme.js, an inline event
handler, a frame other than the front page's reader pane, or any link to or
resource from another website. The site is self-contained: it links only to
its own pages.
"""

import html
import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"
OUT = ROOT / "docs"
SCRIPT = "workbench.js"
THEME = "theme.js"
# The book, made by tools/build_book.py, published as a download if it exists.
BOOK_SRC = ROOT / "book" / "Emet.pdf"
BOOK = "Emet.pdf"

# Where the site sits on its web server. Only the not-found page uses it: that
# page is shown for unknown addresses at any depth, so its links cannot be
# relative. For a site at the top of its own domain, set this to "/".
SITE_PATH = "/Emet/"

# One policy for every page. Scripts, styles and frames may come only from this
# site (there are exactly two scripts, workbench.js on the front page and
# theme.js on every page with a header, and one frame, the reader pane on the
# front page). Nothing else may be loaded, and the browser blocks
# all network requests from the script (default-src 'none'). Forms may submit
# only to this site. The pages contain no links to other websites at all.
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self'; "
       "frame-src 'self'; base-uri 'none'; form-action 'self'")

ROLE_ORDER = {"cited": 0, "context": 1, "reply": 2}
ROLE_GROUP = {
    "cited": "The verse the claim cites",
    "context": "Read it in context",
    "reply": "Other TaNaKh passages",
}

# Fixed wording for the source check on each claim. A claim's "flags" pick
# from these; the build fills in only verse references, so no free text (and
# no commentary) can be added. "no-tanakh" is worked out from the citations.
FLAG_TEXT = {
    "no-tanakh": "This claim cites no verse of the TaNaKh.",
    "not-in-tanakh": "The words {nt} quote{s} are not found in the TaNaKh. The passages below "
                     "are the ones usually proposed as their source.",
    "greek-wording": "{nt} follow{s} the ancient Greek translation of {tanakh}, not the Hebrew. "
                     "The Hebrew text is quoted below.",
    "words-differ": "The words of {nt} differ from the Hebrew text of {tanakh}, which is quoted below.",
    "wrong-book": "{nt} name{s} {named} as the source, but the words are found in {tanakh}.",
    "rework": "The passages listed here do not yet answer this claim fully on their own. They are "
              "being reworked.",
}
FLAG_SHORT = {"no-tanakh": "No TaNaKh verse cited", "not-in-tanakh": "Not in the TaNaKh",
              "greek-wording": "Follows the Greek, not the Hebrew", "words-differ": "Differs from the Hebrew",
              "wrong-book": "Names the wrong book", "rework": "Answer being reworked"}

# The topic each claim is filed under, in the order they are listed. A claim's
# "topic" is one of these keys. They sort the claims; they say nothing about them.
TOPICS = {
    "birth": "Birth and infancy",
    "servant": "The servant in Isaiah",
    "death": "Betrayal, trial and death",
    "rising": "Resurrection and ascension",
    "coming": "When the Messiah comes",
    "david": "King and son of David",
    "prophet": "Ministry and miracles",
    "divine": "The Messiah as God",
    "trinity": "The Trinity",
    "seen": "God seen by men, and angels",
    "sin": "Sin and human nature",
    "blood": "Sacrifice and atonement",
    "faith": "Faith, works and salvation",
    "law": "The Law and its commandments",
    "priest": "Priesthood and Temple",
    "israel": "Covenant, Israel and the nations",
    "types": "Foreshadowings",
    "satan": "Satan",
}

# How a claim is built. A claim's "patterns" name one of these kinds and the
# verse that shows it; the build fills in only the verse reference, so no free
# text can be added. The last two are worked out from the source check and the
# citations. These are draft judgements and the site says so.
PATTERNS = {
    "leftout": ("Nearby words left out", "Words of the passage the claim does not quote: {see}."),
    "shared": ("Same words used of others", "The same or similar words used elsewhere: {see}."),
    "other": ("Other passages passed over", "A passage to set beside it: {see}."),
    "part": ("Part of a prophecy taken", "The same prophecy also says: {see}."),
    "named": ("A name is given", "The name is given in {see}."),
    "own": ("Its own time or speaker", "The time or the speaker is given in {see}."),
    "wording": ("Rests on a translation", "Compare the Hebrew, the 1917 English and the King James wordings of {see}."),
    "word": ("Rests on one word or its form", "Compare the word or its form in {see}."),
    "tense": ("Tense of a verb changed", "Compare the tense of the verbs in {see}."),
    "sign": ("Story or ritual read as a sign", "The story or ritual itself: {see}."),
    "some": ("Some made into all", "Compare who is spoken of in {see}."),
    "mismatch": ("Quotation does not match", "See the source check."),
    "nocite": ("No TaNaKh verse offered", "See the source check."),
}

REF_RE = re.compile(r"^(?P<c1>\d+):(?P<v1>\d+)(?:-(?:(?P<c2>\d+):)?(?P<v2>\d+))?$")
CITE_RE = re.compile(r"^(?P<book>.+) (?P<ref>\d+:\d+(?:-(?:\d+:)?\d+)?)$")

# Citations use King James book names; TaNaKh passages use Hebrew-Bible style
# names ("Samuel I"). The book filter uses the latter for TaNaKh books.
KJV_TO_TANAKH = {
    "1 Samuel": "Samuel I", "2 Samuel": "Samuel II",
    "1 Kings": "Kings I", "2 Kings": "Kings II",
    "1 Chronicles": "Chronicles I", "2 Chronicles": "Chronicles II",
    "Song of Solomon": "Song of Songs",
}
TANAKH_TO_KJV = {v: k for k, v in KJV_TO_TANAKH.items()}

BOOK_GROUPS = [
    ("Torah", ["Genesis", "Exodus", "Leviticus", "Numbers", "Deuteronomy"]),
    ("Prophets", ["Joshua", "Judges", "Samuel I", "Samuel II", "Kings I", "Kings II",
                  "Isaiah", "Jeremiah", "Ezekiel", "Hosea", "Joel", "Amos", "Obadiah",
                  "Jonah", "Micah", "Nahum", "Habakkuk", "Zephaniah", "Haggai",
                  "Zechariah", "Malachi"]),
    ("Writings", ["Psalms", "Proverbs", "Job", "Song of Songs", "Ruth", "Lamentations",
                  "Ecclesiastes", "Esther", "Daniel", "Ezra", "Nehemiah",
                  "Chronicles I", "Chronicles II"]),
    ("New Testament", ["Matthew", "Mark", "Luke", "John", "Acts", "Romans",
                       "1 Corinthians", "2 Corinthians", "Galatians", "Ephesians",
                       "Philippians", "Colossians", "1 Thessalonians", "2 Thessalonians",
                       "1 Timothy", "2 Timothy", "Titus", "Philemon", "Hebrews", "James",
                       "1 Peter", "2 Peter", "1 John", "2 John", "3 John", "Jude",
                       "Revelation"]),
]
BOOK_ORDER = [b for _, books in BOOK_GROUPS for b in books]
NT_BOOKS = set(BOOK_GROUPS[3][1])

# The reader pane on the front page. The frame may only show this site's own
# pages, which run no script; the sandbox also stops it from running script,
# submitting forms, opening windows, or navigating the main window except when
# a link in it is clicked.
READER_IFRAME = ('<iframe id="reader" name="reader" title="Selected claim" src="welcome.html" '
                 'sandbox="allow-same-origin allow-top-navigation-by-user-activation"></iframe>')
SCRIPT_TAG = f'<script src="{SCRIPT}" defer></script>'
# Loaded in <head> without defer, so a chosen theme applies before the page is drawn.
THEME_RE = re.compile(r'<script src="(?:\.\./)*(?:%s)?%s"></script>' % (re.escape(SITE_PATH), re.escape(THEME)))


def esc(text):
    return html.escape(str(text), quote=True)


def load(name):
    return json.loads((DATA / name).read_text("utf-8"))


def claim_number(claim_id):
    return int(claim_id.split("-")[1])


def topic_claims(claims, topic):
    return [c for c in claims if c["topic"] == topic]


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def cite_book(cite):
    """The book a citation is from, under its book-filter name."""
    book = CITE_RE.match(cite)["book"]
    return KJV_TO_TANAKH.get(book, book)


def passage_anchor(p):
    return f'p-{slug(p["book"])}-{slug(p["ref"])}'


# ---------------------------------------------------------------- references

def verse_list(ref, chapters):
    """[(chapter, verse), ...] for a ref like '7:10-16' or '52:13-53:12'.

    `chapters` maps chapter number (str) -> list of verses, used to know where
    a chapter ends when a range crosses into the next one.
    """
    m = REF_RE.match(ref)
    if not m:
        raise ValueError(f"Cannot read reference {ref!r}")
    c1, v1 = int(m["c1"]), int(m["v1"])
    c2 = int(m["c2"]) if m["c2"] else c1
    v2 = int(m["v2"]) if m["v2"] else v1
    out = []
    for c in range(c1, c2 + 1):
        first = v1 if c == c1 else 1
        last = v2 if c == c2 else len(chapters[str(c)])
        if not 1 <= first <= last <= len(chapters[str(c)]):
            raise ValueError(f"no such verses in {ref!r}")
        out.extend((c, v) for v in range(first, last + 1))
    return out


# ---------------------------------------------------------------- page frames

def head(title, up, description="", script=False, theme=False):
    js = f'\n<script src="{up}{THEME}"></script>' if theme else ""
    js += f"\n{SCRIPT_TAG}" if script else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta name="referrer" content="no-referrer">
<title>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<link rel="stylesheet" href="{up}style.css">{js}
</head>"""


def page(title, body, depth, description="", workbench=False, up=None):
    """A full page with the site header. `depth` = folders below docs/.

    `up` replaces the relative path to docs/; only the not-found page passes it,
    and it has no search box.
    """
    fixed = up is not None
    up = up if fixed else "../" * depth
    home = up or "./"
    search = "" if workbench or fixed else f"""
  <form class="top-search" role="search" action="{home}" method="get">
    <label class="visually-hidden" for="top-q">Search claims</label>
    <input id="top-q" type="search" name="q" placeholder="Search, or a claim number" autocomplete="off">
    <button type="submit">Search</button>
  </form>"""
    footer = "" if workbench else f"""
<footer>
  <p><strong>Unverified draft.</strong> Verse lists have not yet been checked against
  a rabbinic source. <a href="{up}about/">About this site</a>.</p>
</footer>"""
    return f"""{head(title, up, description, script=workbench, theme=True)}
<body class="{'app' if workbench else 'doc'}">
<header class="top"><div class="top-inner">
  <a class="brand" href="{home}">Emet <span lang="he">אמת</span></a>
  <nav>
    <a href="{home}"{' aria-current="page"' if workbench else ''}>Claims</a>
    <a href="{up}overview/">Overview</a>
    <a href="{up}patterns/">Patterns</a>
    <a href="{up}lines/">Lines</a>
    <a href="{up}verses/">Passages</a>
    <a href="{up}about/">About</a>{book_link(up)}
  </nav>{search}
  <button id="theme-toggle" class="theme-toggle" type="button" hidden>Theme</button>
</div></header>
<main{' class="wide"' if workbench else ''}>
{body}
</main>{footer}
</body>
</html>
"""


def book_link(up):
    if not BOOK_SRC.exists():
        return ""
    size = f"{BOOK_SRC.stat().st_size / 1_000_000:.0f} MB"
    return f'\n    <a class="book" href="{up}{BOOK}" download title="Download the book, PDF, {size}">Book (PDF)</a>'


def panel(title, body, up):
    """A bare page for the front page's reader pane: no header or footer."""
    return f"""{head(title, up)}
<body class="panel">
{body}
</body>
</html>
"""


# ---------------------------------------------------------------- page parts

def verses_html(verses, chapter_text, lang, highlight, show_chapter):
    parts = []
    for c, v in verses:
        text = chapter_text[str(c)][lang][v - 1] if lang else chapter_text[str(c)][v - 1]
        label = f"{c}:{v}" if show_chapter else str(v)
        cls = ' class="hl"' if (c, v) in highlight else ""
        parts.append(f'<span{cls}><sup>{esc(label)}</sup>{esc(text)}</span>')
    return " ".join(parts)


def kjv_match(p, cited):
    """The citation that is the same verses as this cited passage, or None."""
    if p["role"] != "cited":
        return None
    ref = p.get("kjv") or p["ref"]
    return next((c for c in cited
                 if cite_book(c) == p["book"] and CITE_RE.match(c)["ref"] == ref), None)


def passage_html(p, anchor, tanakh, highlight, kjv_quote=""):
    book, ref = p["book"], p["ref"]
    chapters = tanakh[book]
    verses = verse_list(ref, {c: t["en"] for c, t in chapters.items()})
    multi_chapter = len({c for c, _ in verses}) > 1

    badges = []
    if p.get("kjv"):
        badges.append(f'<span class="badge">KJV: {esc(p["kjv"])}</span>')
    if p.get("verified"):
        badges.append('<span class="badge verified">&#10003; verified</span>')
    source = f'<p class="source">Source: {esc(p["source"])}</p>' if p.get("source") else ""

    en = verses_html(verses, chapters, "en", highlight, multi_chapter)
    he = verses_html(verses, chapters, "he", highlight, multi_chapter)
    count = f'{len(verses)} verse{"s" if len(verses) != 1 else ""}'
    title = f'<h4>{esc(book)} {esc(ref)}</h4>{"".join(badges)}'

    english = f'<div class="en">{en}</div>'
    if kjv_quote:
        english = (f'<div class="compare"><div class="en"><p class="which">English, 1917</p>{en}</div>'
                   f'{kjv_quote}</div>')

    inner = f"""<div class="p-body">
<div class="he" lang="he" dir="rtl">{he}</div>
{english}
{source}</div>
<div class="p-foot">
<span class="attrib">Hebrew: Tanach with Nikkud · English: The Holy Scriptures, 1917 · Hebrew verse numbering</span>
</div>"""

    count = f'<span class="count">{count}</span>' if len(verses) > 1 else ""
    return f"""<section class="passage {p['role']}" id="{anchor}">
<div class="p-head">{title}{count}</div>
{inner}
</section>"""


def kjv_verses(cite, kjv):
    m = CITE_RE.match(cite)
    verses = verse_list(m["ref"], kjv[m["book"]])
    multi = len({c for c, _ in verses}) > 1
    return verses_html(verses, kjv[m["book"]], None, set(), multi)


def kjv_column(index, cite, kjv):
    """The King James wording of a cited verse, set beside the same verse from the Hebrew."""
    return (f'<div class="kjv" id="cite-{index}"><p class="which">King James Version, {esc(cite)}</p>'
            f'{kjv_verses(cite, kjv)}</div>')


def citation_html(index, cite, kjv):
    head_html = f'<h3>{esc(cite)}</h3><span class="ed">KJV</span>'
    return f"""<div class="cite" id="cite-{index}">
<div class="cite-head">{head_html}</div>
<blockquote>{kjv_verses(cite, kjv)}</blockquote>
</div>"""


def cited_books(claim):
    return sorted({cite_book(c) for c in claim["cited"]}, key=BOOK_ORDER.index)


def answer_books(claim):
    return sorted({p["book"] for p in claim["passages"]}, key=BOOK_ORDER.index)


def search_text(claim):
    """Everything the search box should find this claim by, in lower case."""
    parts = [claim["id"], str(claim_number(claim["id"])), claim["claim"]]
    for cite in claim["cited"]:
        parts.append(cite)
        parts.append(cite_book(cite))  # so "Samuel I" finds "1 Samuel 7:12"
    for p in claim["passages"]:
        parts.append(f'{p["book"]} {p["ref"]}')
        parts.append(TANAKH_TO_KJV.get(p["book"], ""))  # so "1 Samuel" finds "Samuel I"
        parts.extend(p.get(k) or "" for k in ("kjv", "source"))
    for f in claim_flags(claim):
        parts.append(FLAG_SHORT[f["kind"]])
        parts.append(f'check:{f["kind"]}')  # exact, for the overview page's links
    parts.extend(f"pattern:{k}." for k in pattern_kinds(claim))  # exact, for the patterns page's links
    parts.extend(chapter_words(claim))  # exact, for the overview's chapter maps
    return " ".join(x for x in parts if x).lower()


def ref_span(ref):
    """'7:10-16' -> (7, 10, 7, 16)."""
    m = REF_RE.match(ref)
    c1, v1 = int(m["c1"]), int(m["v1"])
    c2 = int(m["c2"] or c1)
    return c1, v1, c2, int(m["v2"] or v1)


def claim_spans(claim):
    """Every stretch of verses the claim cites or is answered from: {(book, c1, v1, c2, v2)}.

    A passage whose King James numbering differs is listed under both.
    """
    spans = {(cite_book(c), *ref_span(CITE_RE.match(c)["ref"])) for c in claim["cited"]}
    for p in claim["passages"]:
        for ref in (p["ref"], p.get("kjv") or ""):
            if REF_RE.match(ref):
                spans.add((p["book"], *ref_span(ref)))
    return spans


def refs_attr(claim):
    """claim_spans() for the search box: 'isaiah:7.10.7.16 matthew:1.22.1.23'."""
    order = sorted(claim_spans(claim), key=lambda s: (BOOK_ORDER.index(s[0]), s[1:]))
    return " ".join(f'{slug(b)}:{".".join(map(str, span))}' for b, *span in order)


def related_claims(claim, claims):
    """Other claims that cite some of the same TaNaKh verses."""
    mine = [p for p in claim["passages"] if p["role"] == "cited"]
    return [c for c in claims if c is not claim and any(
        ranges_overlap(p["book"], p["ref"], q["book"], q["ref"])
        for p in mine for q in c["passages"] if q["role"] == "cited")]


def anchors_for(passages):
    """A unique id for each passage on a claim page, in display order."""
    seen, out = {}, []
    for p in passages:
        a = passage_anchor(p)
        seen[a] = seen.get(a, 0) + 1
        out.append(a if seen[a] == 1 else f"{a}-{seen[a]}")
    return out


# ---------------------------------------------------------------- claim pages

def claim_flags(claim):
    """The claim's source-check flags, including "no-tanakh" when it cites no TaNaKh verse."""
    flags = list(claim.get("flags", []))
    # "Not in the TaNaKh" already says it; don't also say "no TaNaKh verse cited".
    if all(cite_book(c) in NT_BOOKS for c in claim["cited"]) and \
            not any(f["kind"] == "not-in-tanakh" for f in flags):
        flags.insert(0, {"kind": "no-tanakh"})
    return flags


def pattern_kinds(claim):
    """The claim's pattern kinds: those listed for it, and the two worked out from its flags."""
    kinds = [t["kind"] for t in claim.get("patterns", [])]
    flags = {f["kind"] for f in claim_flags(claim)}
    if flags - {"no-tanakh", "rework"}:
        kinds.append("mismatch")
    if "no-tanakh" in flags:
        kinds.append("nocite")
    return list(dict.fromkeys(kinds))


def ranked_patterns(claims):
    """The patterns in use, most claims first: ([kind, ...], {kind: number of claims})."""
    number = {k: sum(1 for c in claims if k in pattern_kinds(c)) for k in PATTERNS}
    return sorted((k for k in PATTERNS if number[k]), key=lambda k: -number[k]), number


def patterns_html(claim, passages, anchors, top):
    see = {t["kind"]: t["see"] for t in claim.get("patterns", [])}
    items = ""
    for k in pattern_kinds(claim):
        title, text = PATTERNS[k]
        link = ""
        if k in see:
            m = CITE_RE.match(see[k])
            # the narrowest of the claim's passages that holds the verse
            a = min(((p, a) for p, a in zip(passages, anchors)
                     if ranges_overlap(m["book"], m["ref"], p["book"], p["ref"])),
                    key=lambda pa: len(pa[0]["ref"]))[1]
            link = f'<a href="#{a}">{esc(see[k])}</a>'
        items += (f'<li><a class="tag" href="../?q=pattern:{k}."{top}>{esc(title)}</a> '
                  f'{esc(text).format(see=link)}</li>')
    return (f'<section class="patterns" aria-label="Patterns"><h2>Patterns <span class="hint">draft</span></h2>'
            f'<ul>{items}</ul></section>') if items else ""


def line_number(line):
    return int(line["id"][2:])


def claim_lines(claim, lines):
    """[(line, position in it)] for each line the claim is in."""
    return [(line, line["claims"].index(claim["id"])) for line in lines if claim["id"] in line["claims"]]


def lines_html(claim, lines, in_panel):
    """Where the claim stands in each line it belongs to, with the claims before and after it."""
    top = ' target="_top"' if in_panel else ""

    def link(cid):
        n = claim_number(cid)
        return f'<a href="{"../?c=" if in_panel else "../"}{n}{"" if in_panel else "/"}"{top}>{esc(cid)}</a>'

    items = ""
    for line, k in claim_lines(claim, lines):
        ids, n = line["claims"], line_number(line)
        items += (f'<li><a class="tag" href="../lines/#l{n}"{top}>Line {n}</a> Step {k + 1} of {len(ids)}.'
                  + (f" Before it: {link(ids[k - 1])}." if k else "")
                  + (f" After it: {link(ids[k + 1])}." if k + 1 < len(ids) else "") + "</li>")
    return (f'<section class="patterns" aria-label="Lines"><h2>Lines <span class="hint">draft</span></h2>'
            f'<ul>{items}</ul></section>') if items else ""


def and_list(items):
    items = list(items)
    return items[0] if len(items) == 1 else ", ".join(items[:-1]) + " and " + items[-1]


def flag_text(f):
    """The fixed wording of one flag, with its verse references filled in."""
    nt = f.get("nt", [])
    return FLAG_TEXT[f["kind"]].format(nt=and_list(nt) if nt else "", s="" if len(nt) > 1 else "s",
                                       tanakh=f.get("tanakh", ""), named=f.get("named", ""))


def flags_html(claim):
    flags = claim_flags(claim)
    if not flags:
        return ""
    items = "".join(
        f'<li class="flag {f["kind"]}"><strong>{esc(FLAG_SHORT[f["kind"]])}.</strong> '
        + esc(flag_text(f))
        + "</li>" for f in flags)
    return f'<section class="source-check" aria-label="Source check"><ul>{items}</ul></section>'


def claim_article(i, claims, tanakh, kjv, status_note, in_panel, lines=()):
    """The body of a claim: used for the full page /n/ and the reader pane /n/panel.html."""
    claim = claims[i]
    n = claim_number(claim["id"])
    passages = sorted(claim["passages"], key=lambda p: ROLE_ORDER[p["role"]])
    anchors = anchors_for(passages)
    # In the reader pane, links to other pages of the site open in the main window.
    top = ' target="_top"' if in_panel else ""

    # Verses the claim itself cites, highlighted wherever they appear in a
    # wider passage on the same page.
    highlight = {}
    for p in passages:
        if p["role"] == "cited":
            chapters = {c: t["en"] for c, t in tanakh[p["book"]].items()}
            highlight.setdefault(p["book"], set()).update(verse_list(p["ref"], chapters))

    # A cited TaNaKh verse is shown once, its King James wording beside the Hebrew's.
    beside = {}
    for p, a in zip(passages, anchors):
        cite = kjv_match(p, claim["cited"])
        if cite and cite not in beside:
            beside[cite] = a
    number = {c: k for k, c in enumerate(claim["cited"], 1)}
    column = {a: kjv_column(number[c], c, kjv) for c, a in beside.items()}

    groups, toc = [], []
    for role in ROLE_ORDER:
        these = [(p, a) for p, a in zip(passages, anchors) if p["role"] == role]
        if not these:
            continue
        hint = ('<p class="hint">Highlighted verses are the ones the claim cites.</p>'
                if role == "context" and highlight else "")
        cards = "".join(passage_html(p, a, tanakh,
                                     set() if role == "cited" else highlight.get(p["book"], set()),
                                     column.get(a, ""))
                        for p, a in these)
        groups.append(f'<h3 class="group-h {role}">{esc(ROLE_GROUP[role])}</h3>{hint}{cards}')
        toc.extend(f'<li><a class="chip {role}" href="#{a}">{esc(p["book"])} {esc(p["ref"])}</a></li>'
                   for p, a in these)

    cites = "".join(f'<li><a class="chip ext" href="#{beside.get(c, f"cite-{k}")}">{esc(c)}</a></li>'
                    for k, c in enumerate(claim["cited"], 1))
    quoted = "".join(citation_html(k, c, kjv) for k, c in enumerate(claim["cited"], 1) if c not in beside)
    quoted = quoted and f"""<section class="cited-by-claim">
<h2>What the claim cites</h2>
{quoted}
</section>"""

    related = "".join(
        f'<li><a href="{"../?c=" if in_panel else "../"}{claim_number(c["id"])}{"" if in_panel else "/"}"{top}>'
        f'<span class="id">{esc(c["id"])}</span> {esc(c["claim"])}</a></li>'
        for c in related_claims(claim, claims))
    related = related and f"""<section class="related">
<h2>Other claims that cite the same verses</h2>
<ul>{related}</ul>
</section>"""

    def book_links(books, where):
        return " ".join(f'<a class="tag" href="../?book={slug(b)}&amp;in={where}"{top}>{esc(b)}</a>'
                        for b in books)

    actions = (f'<a class="btn" href="./" target="_top">Open full page &#8599;</a>' if in_panel
               else f'<a class="btn" href="../?c={n}">Open in workbench</a>')

    # A claim still being reworked may have only the verses it cites, and no answer yet.
    answered = any(p["role"] != "cited" for p in claim["passages"])
    toc_label = "Answered from" if answered else "Passages (no answer yet)"

    return f"""<article class="claim">
<header class="card claim-head">
<div class="claim-top"><p class="claim-id"><span class="claim-kind">Evangelical claim</span> {esc(claim['id'])}</p>{actions}</div>
<h1>{esc(claim['claim'])}</h1>
<dl class="facts">
<dt>Cites</dt><dd><ul class="chips">{cites}</ul></dd>
<dt>{toc_label}</dt><dd><ul class="chips">{''.join(toc)}</ul></dd>
<dt>Topic</dt><dd class="tags"><a class="tag" href="../?topic={claim['topic']}"{top}>{esc(TOPICS[claim['topic']])}</a></dd>
<dt>More claims</dt><dd class="tags"><span class="sep">citing</span> {book_links(cited_books(claim), 'cites')}
<span class="sep">answered from</span> {book_links(answer_books(claim), 'answers')}</dd>
</dl>
</header>
{flags_html(claim)}
{patterns_html(claim, passages, anchors, top)}
{lines_html(claim, lines, in_panel)}
<p class="draft">{esc(claim.get('status_note') or status_note)}</p>
{quoted}
<section class="tanakh">
<h2>The TaNaKh passages</h2>
{''.join(groups)}
</section>
{related}
</article>"""


def claim_page(i, claims, tanakh, kjv, status_note, lines=()):
    claim = claims[i]

    def nav_link(j, rel, label):
        if not 0 <= j < len(claims):
            return "<span></span>"
        return f'<a class="btn" rel="{rel}" href="../{claim_number(claims[j]["id"])}/">{label}</a>'

    prev_link = nav_link(i - 1, "prev", f'&larr; {esc(claims[i - 1]["id"])}' if i > 0 else "")
    next_link = nav_link(i + 1, "next", f'{esc(claims[i + 1]["id"])} &rarr;' if i + 1 < len(claims) else "")
    body = (claim_article(i, claims, tanakh, kjv, status_note, in_panel=False, lines=lines)
            + f'\n<nav class="prevnext">{prev_link}<a class="btn" href="../">All claims</a>{next_link}</nav>')
    return page(f"Evangelical claim {claim['id']}: {claim['claim']} · Emet", body, depth=1,
                description=f"Evangelical claim {claim['id']} and the TaNaKh passages listed in answer. "
                            f"The claim: {claim['claim']}")


def claim_panel(i, claims, tanakh, kjv, status_note, lines=()):
    claim = claims[i]
    body = claim_article(i, claims, tanakh, kjv, status_note, in_panel=True, lines=lines)
    return panel(f"{claim['id']} · Emet", body, up="../")


def retired_page(claim, in_panel):
    """What a retired claim's address shows, so that old links still lead somewhere."""
    top = ' target="_top"' if in_panel else ""
    body = f"""<h1>{esc(claim['id'])}</h1>
<p>This claim is not in use.</p>
<p><a class="btn" href="../"{top}>See all the claims</a></p>"""
    if in_panel:
        return panel(f"{claim['id']} · Emet", body, up="../")
    return page(f"{claim['id']} · Emet", body, depth=1, description=f"{claim['id']} is not in use.")


def without_retired(doc):
    """The document with only the claims in use. Retired ones stay in the data until the next renumbering."""
    return {**doc, "claims": [c for c in doc["claims"] if not c.get("retired")]}


# ---------------------------------------------------------------- front page

def book_options(claims):
    counts = {}
    for c in claims:
        for b in set(cited_books(c)) | set(answer_books(c)):
            counts[b] = counts.get(b, 0) + 1
    groups = []
    for group, books in BOOK_GROUPS:
        opts = "".join(f'<option value="{slug(b)}">{esc(b)} ({counts[b]})</option>'
                       for b in books if b in counts)
        if opts:
            groups.append(f'<optgroup label="{esc(group)}">{opts}</optgroup>')
    return "".join(groups)


def topic_options(claims):
    return "".join(f'<option value="{t}">{esc(label)} ({len(topic_claims(claims, t))})</option>'
                   for t, label in TOPICS.items())


def result_row(claim):
    n = claim_number(claim["id"])
    cites = " ".join(slug(b) for b in cited_books(claim))
    answers = " ".join(slug(b) for b in answer_books(claim))
    count = len(claim["passages"])
    return (f'<li data-n="{n}" data-search="{esc(search_text(claim))}" '
            f'data-topic="{claim["topic"]}" data-refs="{refs_attr(claim)}" '
            f'data-cites="{cites}" data-answers="{answers}">'
            f'<a class="row" href="{n}/">'
            f'<span class="id">{esc(claim["id"])}</span>'
            f'<span class="text">{esc(claim["claim"])}</span>'
            f'<span class="refs">{esc(" · ".join(claim["cited"]))}</span>'
            f'<span class="pcount">{count} passage{"s" if count != 1 else ""}'
            + "".join(f' <span class="rflag">{esc(FLAG_SHORT[f["kind"]])}</span>' for f in claim_flags(claim))
            + '</span>'
            f'</a></li>')


def index_page(doc):
    claims = doc["claims"]
    grid = "".join(f'<a href="{claim_number(c["id"])}/">{claim_number(c["id"])}</a>' for c in claims)
    rows = "\n".join(result_row(c) for c in claims)
    body = f"""<div class="workbench">
<form id="search" class="toolbar" role="search" action="./" method="get">
  <div class="search-row">
    <label class="visually-hidden" for="q">Search by claim number, word or verse</label>
    <input id="q" type="search" name="q" placeholder="Search: 42, virgin, Isaiah 53:5"
      autocomplete="off" spellcheck="false" enterkeyhint="go">
    <button type="submit">Go</button>
  </div>
  <div class="book-row">
    <label class="visually-hidden" for="topic">Topic</label>
    <select id="topic" name="topic"><option value="">All topics</option>{topic_options(claims)}</select>
    <label class="visually-hidden" for="book">Book</label>
    <select id="book" name="book"><option value="">All books</option>{book_options(claims)}</select>
    <fieldset id="where" class="seg">
      <legend class="visually-hidden">Where the book appears</legend>
      <label><input type="radio" name="in" value="" checked><span>Any</span></label>
      <label><input type="radio" name="in" value="cites"><span>Cited</span></label>
      <label><input type="radio" name="in" value="answers"><span>In answer</span></label>
    </fieldset>
    <a class="clear" href="./">Clear</a>
  </div>
  <p class="kbd-hint">Number + <kbd>Enter</kbd> opens a claim · <kbd>/</kbd> search · <kbd>&uarr;</kbd><kbd>&darr;</kbd> results</p>
</form>
<section class="wb-results" aria-labelledby="list-heading">
<div class="results-head">
<h2 id="list-heading">All {len(claims)} evangelical claims</h2>
<p id="search-status" class="search-status" role="status" aria-live="polite"></p>
</div>
<ol id="claims" class="results">
{rows}
</ol>
<section id="numbers" class="numbers">
<h3>All claim numbers</h3>
<nav class="grid" aria-label="Claims by number">{grid}</nav>
</section>
<p class="draft results-draft">{esc(doc['status_note'])} <a href="about/">About this site</a>.</p>
</section>
<section id="reader-pane" class="wb-reader" aria-label="Reader">
{READER_IFRAME}
</section>
</div>"""
    return page("Emet: evangelical claims and the TaNaKh passages listed in answer",
                body, depth=0, description=doc["subtitle"], workbench=True)


def welcome_panel(doc, counts):
    body = f"""<div class="welcome">
<h1>Emet <span lang="he">אמת</span></h1>
<p class="lede">{esc(doc['subtitle'])}.</p>
<p>Pick a claim from the list to read it here. Its full page is one click away.</p>
<h2>Finding claims</h2>
<ul>
<li><strong>By number.</strong> Type <kbd>42</kbd> and press <kbd>Enter</kbd>. In a debate,
the address <code>/42</code> works too.</li>
<li><strong>By verse.</strong> <em>Isaiah 53:5</em>, <em>Acts 2</em>, <em>ps 22:16</em>. King James
and Hebrew numbering both work.</li>
<li><strong>By words.</strong> <em>virgin</em>, <em>suffering servant</em>. Every word must appear;
matches are highlighted.</li>
<li><strong>By book.</strong> Choose a book, then whether the claim <em>cites</em> it or is
<em>answered</em> from it.</li>
<li><strong>Keys.</strong> <kbd>/</kbd> to search, <kbd>&uarr;</kbd> <kbd>&darr;</kbd> to step
through the results.</li>
</ul>
<h2>Topics</h2>
{topic_bars(doc["claims"], "", ' target="_top"')}
<p><a href="overview/" target="_top">Every chapter cited or answered from</a> ·
<a href="lines/" target="_top">Claims often raised one after another</a></p>
<h2>Reading a claim</h2>
<ul class="legend">
<li><span class="dot cited"></span>The verse the claim cites, in Hebrew and in the 1917 English beside the
King James wording.</li>
<li><span class="dot context"></span>The verses around it; the cited verse is highlighted.</li>
<li><span class="dot reply"></span>Other TaNaKh passages on the same question.</li>
</ul>
<p class="stats">{counts['claims']} claims · {counts['passages']} TaNaKh passages ·
{counts['verified']} verified</p>
<p class="draft">{esc(doc['status_note'])}</p>
</div>"""
    return panel("Emet", body, up="")


# ---------------------------------------------------------------- other pages

def bar_rows(rows, top="", below=False):
    """A bar chart as a table: [(label, href, count)] or [(label, href, count, note)].

    One colour; every bar carries its number. A note (already HTML) goes under the
    label, or with `below` in a row of its own under the bar. The bars are <rect>
    elements because the site's policy forbids inline styles.
    """
    most = max(row[2] for row in rows)
    body = ""
    for label, href, count, *note in rows:
        name = f'<a href="{href}"{top}>{esc(label)}</a>' if href else esc(label)
        note = note[0] if note else ""
        under = f'<span class="sub">{note}</span>' if note and not below else ""
        body += (f'<tr><th scope="row">{name}{under}</th>'
                 f'<td class="bar"><svg width="100%" height="14" aria-hidden="true">'
                 f'<rect width="{100 * count / most:.1f}%" height="14" rx="3"/></svg></td>'
                 f'<td class="num">{count}</td></tr>')
        if note and below:
            body += f'<tr class="below"><td colspan="3">{note}</td></tr>'
    return f'<table class="bars">{body}</table>'


def topic_bars(claims, up, top=""):
    return bar_rows([(label, f"{up or './'}?topic={t}", len(topic_claims(claims, t)))
                     for t, label in TOPICS.items()], top)


# Shades of the chapter map: the smallest number of claims for each.
SHADES = [(1, "1"), (2, "2–3"), (4, "4–5"), (6, "6–8"), (9, "9 or more")]


def shade(count):
    return sum(1 for least, _ in SHADES if count >= least)


def role_chapters(claim, roles):
    """{(book, chapter)} of the claim's passages shown in these roles, in Hebrew numbering."""
    found = set()
    for p in claim["passages"]:
        if p["role"] in roles:
            c1, _, c2, _ = ref_span(p["ref"])
            found.update((p["book"], ch) for ch in range(c1, c2 + 1))
    return found


# The two chapter maps: the search word that lists a cell's claims, and the roles it counts.
CHAPTER_MAPS = {"cites": ("cited",), "answer": ("context", "reply")}


def chapter_words(claim):
    """Exact search words for the chapter maps' links, such as "cites:isaiah-53."."""
    return [f"{word}:{slug(book)}-{ch}." for word, roles in CHAPTER_MAPS.items()
            for book, ch in sorted(role_chapters(claim, roles))]


def chapter_map(claims, word):
    """Chapters shaded by the number of claims with a passage there in the given roles."""
    count = {}
    for c in claims:
        for book, chapter in role_chapters(c, CHAPTER_MAPS[word]):
            count.setdefault(book, {}).setdefault(chapter, 0)
            count[book][chapter] += 1
    key = "".join(f'<li><span class="cell s{i}"></span>{label}</li>' for i, (_, label) in enumerate(SHADES, 1))
    out = [f'<ul class="map-key" aria-label="Claims per chapter"><li>Claims per chapter:</li>{key}</ul>']
    for group, books in BOOK_GROUPS[:3]:
        rows = ""
        for b in books:
            if b not in count:
                continue
            cells = "".join(
                f'<a class="cell s{shade(n)}" href="../?q={word}:{slug(b)}-{ch}." '
                f'title="{esc(b)} {ch}: {n} claim{"s" if n != 1 else ""}" '
                f'aria-label="{esc(b)} {ch}, {n} claim{"s" if n != 1 else ""}">{ch}</a>'
                for ch, n in sorted(count[b].items()))
            total = sum(1 for c in claims if any(book == b for book, _ in role_chapters(c, CHAPTER_MAPS[word])))
            rows += (f'<tr><th scope="row">{esc(b)}<span class="sub">{total} claim{"s" if total != 1 else ""}</span></th>'
                     f'<td><div class="cells">{cells}</div></td></tr>')
        if rows:
            out.append(f'<h3>{esc(group)}</h3><table class="chapter-map">{rows}</table>')
    return "".join(out)


def overview_page(doc):
    claims = doc["claims"]
    kinds = [(FLAG_SHORT[k], f"../?q=check:{k}",
              sum(1 for c in claims if any(f["kind"] == k for f in claim_flags(c)))) for k in FLAG_SHORT if k != "rework"]
    rework = sum(1 for c in claims if any(f["kind"] == "rework" for f in c.get("flags", [])))
    nt = [(b, f"../?book={slug(b)}&amp;in=cites", sum(1 for c in claims if b in cited_books(c)))
          for b in BOOK_GROUPS[3][1]]
    nt = sorted((r for r in nt if r[2]), key=lambda r: -r[2])
    body = f"""<h1>Overview</h1>
<p class="lede">All {len(claims)} claims by topic, by chapter and by source check. Choose anything to list its claims.</p>
<p class="draft">The answers to {rework} of these claims are still being reworked: <a href="../?q=check:rework">list them</a>.</p>
<p class="chips toc"><a class="chip" href="#topics">Topics</a><a class="chip" href="#chapters">Chapters cited</a><a
class="chip" href="#answers">Chapters in answer</a><a class="chip" href="#source-check">Source check</a><a
class="chip" href="#new-testament">New Testament books</a></p>
<section id="topics" class="card chart">
<h2>Claims by topic</h2>
{topic_bars(claims, "../")}
</section>
<section id="chapters" class="card chart">
<h2>Chapters the claims cite</h2>
<p class="hint">TaNaKh chapters holding a verse that a claim cites. Hebrew chapter numbers.</p>
{chapter_map(claims, "cites")}
</section>
<section id="answers" class="card chart">
<h2>Chapters listed in answer</h2>
<p class="hint">Chapters holding a verse&#x27;s context or another passage listed against a claim.</p>
{chapter_map(claims, "answer")}
</section>
<section id="source-check" class="card chart">
<h2>Claims by source check</h2>
<p class="hint">A claim can carry more than one.</p>
{bar_rows(kinds)}
</section>
<section id="new-testament" class="card chart">
<h2>Claims by New Testament book cited</h2>
{bar_rows(nt)}
</section>"""
    return page("Overview · Emet", body, depth=1,
                description="The claims by topic, by chapter and by source check.")


def cited_verses(claim, tanakh):
    return {(p["book"], v) for p in claim["passages"] if p["role"] == "cited"
            for v in verse_list(p["ref"], {k: t["en"] for k, t in tanakh[p["book"]].items()})}


def meter(part, whole, height=14):
    """A bar filled to part of whole, on a track."""
    return (f'<svg width="100%" height="{height}" aria-hidden="true">'
            f'<rect class="track" width="100%" height="{height}" rx="3"/>'
            f'<rect width="{100 * part / whole:.1f}%" height="{height}" rx="3"/></svg>')


def share_rows(rows):
    """Bars out of their own total: [(label, part, whole)]."""
    return '<table class="bars">' + "".join(
        f'<tr><th scope="row">{esc(label)}</th><td class="bar">{meter(part, whole)}</td>'
        f'<td class="num wide">{part} of {whole}</td></tr>' for label, part, whole in rows) + "</table>"


# Shades of the pattern grid: the smallest share of a topic's claims for each, in per cent.
SHARES = [(0, "under a quarter"), (25, "a quarter or more"), (50, "half or more"), (75, "three quarters or more")]


def share_level(part, whole):
    return sum(1 for least, _ in SHARES if 100 * part >= least * whole)


def pattern_map(claims, kinds):
    """Topics down, patterns across. Each cell is the number of claims, links to them,
    and is shaded by its share of the topic, so small and large topics compare fairly."""
    letters = {k: chr(65 + i) for i, k in enumerate(kinds)}
    head = "".join(f'<th scope="col"><span class="pm-name">{esc(PATTERNS[k][0])}</span>'
                   f'<abbr class="pm-letter" title="{esc(PATTERNS[k][0])}">{letters[k]}</abbr></th>' for k in kinds)
    rows = ""
    for t, label in TOPICS.items():
        these = topic_claims(claims, t)
        cells = ""
        for k in kinds:
            n = sum(1 for c in these if k in pattern_kinds(c))
            name = f"{label}, {PATTERNS[k][0]}: {n} of {len(these)} claims"
            cells += (f'<td><a class="cell p{share_level(n, len(these))}" href="../?q=pattern:{k}.&amp;topic={t}" '
                      f'title="{esc(name)}" aria-label="{esc(name)}">{n}</a></td>' if n else "<td></td>")
        rows += f'<tr><th scope="row">{esc(label)}</th>{cells}<td class="pm-total">{len(these)}</td></tr>'
    shades = "".join(f'<li><span class="cell p{i}"></span>{label}</li>' for i, (_, label) in enumerate(SHARES, 1))
    key = "".join(f"<li><b>{letters[k]}</b> {esc(PATTERNS[k][0])}</li>" for k in kinds)
    return (f'<ul class="map-key"><li>Share of the topic&#x27;s claims:</li>{shades}</ul>'
            f'<ul class="map-key pm-key">{key}</ul>'
            f'<table class="pattern-map"><thead><tr><th></th>{head}'
            f'<th scope="col" class="pm-total"><span class="pm-name">Claims in the topic</span>'
            f'<abbr class="pm-letter" title="Claims in the topic">All</abbr></th></tr></thead>'
            f'<tbody>{rows}</tbody></table>')


def pattern_figures(claims, tanakh):
    """The counts behind the patterns page's other charts, shared with the book."""
    # how many TaNaKh verses each claim rests on
    sizes = [n for n in (len(cited_verses(c, tanakh)) for c in claims) if n]
    verses = [(label, sum(1 for n in sizes if lo <= n <= hi)) for label, lo, hi in
              [("1 verse", 1, 1), ("2 verses", 2, 2), ("3 verses", 3, 3), ("4 or 5 verses", 4, 5),
               ("6 or more verses", 6, 999)]]

    # New Testament passages with a source-check label, of all those cited
    cited, labelled = {}, {}
    for c in claims:
        for x in c["cited"]:
            if cite_book(x) in NT_BOOKS:
                cited.setdefault(cite_book(x), set()).add(x)
        for f in c.get("flags", []):
            for nt in f.get("nt", []):
                m = CITE_RE.match(nt)
                labelled.setdefault(m["book"], set()).update(
                    x for x in c["cited"] if cite_book(x) == m["book"]
                    and ranges_overlap(m["book"], m["ref"], m["book"], CITE_RE.match(x)["ref"]))
    nt = sorted(((b, len(labelled.get(b, ())), len(xs)) for b, xs in cited.items() if len(xs) >= 5),
                key=lambda r: -r[1] / r[2])

    # TaNaKh books by claims that cite a verse of them
    books = [(b, sum(1 for c in claims if b in cited_books(c))) for _, group in BOOK_GROUPS[:3] for b in group]
    books = sorted((r for r in books if r[1] >= 3), key=lambda r: -r[1])

    # chapters whose verses are listed as separate answers: [((book, chapter), {claim id: number})]
    answers = {}
    for c in claims:
        for p in c["passages"]:
            if p["role"] == "reply":
                c1, _, c2, _ = ref_span(p["ref"])
                for ch in range(c1, c2 + 1):
                    answers.setdefault((p["book"], ch), {})[c["id"]] = claim_number(c["id"])
    best = sorted(answers.items(), key=lambda kv: (-len(kv[1]), BOOK_ORDER.index(kv[0][0]), kv[0][1]))[:12]

    paired = [c for c in claims if cited_verses(c, tanakh) and any(cite_book(x) in NT_BOOKS for x in c["cited"])]
    tiles = [(sum(1 for n in sizes if n == 1), len(sizes),
              "claims that rest on TaNaKh verses rest on a single verse"),
             (sum(1 for c in paired if any(f["kind"] != "rework" for f in c.get("flags", []))), len(paired),
              "claims that pair a New Testament passage with the TaNaKh carry a source-check label"),
             (sum(1 for c in claims if "leftout" in pattern_kinds(c)), len(claims),
              "claims leave nearby words of the passage out")]
    return {"verses": verses, "labelled": nt, "books": books, "answers": best, "tiles": tiles}


def patterns_page(doc, tanakh):
    claims = doc["claims"]
    kinds, number = ranked_patterns(claims)
    bars = bar_rows([(f"{chr(65 + i)}. {PATTERNS[k][0]}", f"../?q=pattern:{k}.", number[k],
                      esc(PATTERNS[k][1].format(see="a verse on the page"))) for i, k in enumerate(kinds)])

    fig = pattern_figures(claims, tanakh)
    sizes_rows = [(label, None, n) for label, n in fig["verses"]]
    nt = fig["labelled"]
    books = [(b, f"../?book={slug(b)}&amp;in=cites", n) for b, n in fig["books"]]
    best_bars = bar_rows([(f"{b} {ch}", None, len(ids),
                           " ".join(f'<a class="chip" href="../{n}/">{esc(i)}</a>' for i, n in sorted(ids.items())))
                          for (b, ch), ids in fig["answers"]], below=True)
    tiles = "".join(f'<li class="card tile"><strong>{part} of {whole}</strong> {esc(text)}{meter(part, whole, 6)}</li>'
                    for part, whole, text in fig["tiles"])
    body = f"""<h1>Patterns</h1>
<p class="lede">How the {len(claims)} claims are built. Choose a bar or a number to list its claims; each
claim&#x27;s page links the verse that shows the pattern.</p>
<p class="draft">Draft. The patterns were sorted by judgement and have not been checked by a rabbi. A claim can have
several. The counts describe the claims collected here, not how often they are used.</p>
<p class="chips toc"><a class="chip" href="#kinds">Patterns</a><a class="chip" href="#topics">By topic</a><a
class="chip" href="#verses">Verses per claim</a><a class="chip" href="#new-testament">New Testament</a><a
class="chip" href="#books">TaNaKh books</a><a class="chip" href="#answers">Answers used most</a></p>
<ul class="tiles">{tiles}</ul>
<section id="kinds" class="card chart">
<h2>Claims by pattern</h2>
<p class="hint">Under each pattern: what its link on a claim&#x27;s page points to.</p>
{bars}
</section>
<section id="topics" class="card chart">
<h2>Patterns by topic</h2>
<p class="hint">Each number is a count of claims. The shade shows its share of the topic, so a pattern
that runs through a small topic stands out as much as one in a large topic.</p>
{pattern_map(claims, kinds)}
</section>
<section id="verses" class="card chart">
<h2>TaNaKh verses each claim rests on</h2>
{bar_rows(sizes_rows)}
</section>
<section id="new-testament" class="card chart">
<h2>New Testament passages with a source-check label</h2>
<p class="hint">Of the passages cited, in books cited five times or more. Not every passage cited is a quotation.</p>
{share_rows(nt)}
</section>
<section id="books" class="card chart">
<h2>TaNaKh books cited</h2>
<p class="hint">Claims that cite the book, for books cited by three claims or more.</p>
{bar_rows(books)}
</section>
<section id="answers" class="card chart">
<h2>Answers used most</h2>
<p class="hint">Chapters listed under &#x201c;Other TaNaKh passages&#x201d;, by number of claims.</p>
{best_bars}
</section>"""
    return page("Patterns · Emet", body, depth=1,
                description="How the claims are built: patterns by topic, verse and book.")


def lines_page(doc):
    """The lines: claims often raised one after another, each in its order."""
    by = {c["id"]: c for c in doc["claims"]}
    lines = doc.get("lines", [])
    cards = ""
    for line in lines:
        n = line_number(line)
        rows = "".join(
            f'<li><a href="../{claim_number(i)}/"><span class="id">{esc(i)}</span>'
            f'<span>{esc(by[i]["claim"])}<span class="refs">{esc(" · ".join(by[i]["cited"]))}</span></span></a></li>'
            for i in line["claims"])
        cards += f'<section id="l{n}" class="card chart line"><h2>Line {n}</h2><ol>{rows}</ol></section>'
    toc = "".join(f'<a class="chip" href="#l{line_number(l)}">Line {line_number(l)}</a>' for l in lines)
    body = f"""<h1>Lines</h1>
<p class="lede">Claims often raised one after another, in the order they tend to come. A line ends where
no next claim usually follows.</p>
<p class="draft">Draft. The lines were ordered by judgement, not from a record of debates. The address
<code>/l1</code> opens Line 1, and so on.</p>
<p class="chips toc">{toc}</p>
{cards}"""
    return page("Lines · Emet", body, depth=1,
                description="Claims often raised one after another, in order.")


def line_alias_page(n, in_use):
    """A tiny page that forwards /l1/ to Line 1 on the lines page, or to the top if there is no such line now."""
    where = f"../lines/#l{n}" if in_use else "../lines/"
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta http-equiv="refresh" content="0; url={where}">
<title>Emet</title>
</head>
<body><p><a href="{where}">Continue to the lines</a></p></body>
</html>
"""


def verses_page(doc):
    by_book = {}
    for c in doc["claims"]:
        passages = sorted(c["passages"], key=lambda p: ROLE_ORDER[p["role"]])
        for p, a in zip(passages, anchors_for(passages)):
            refs = by_book.setdefault(p["book"], {}).setdefault(p["ref"], {})
            refs.setdefault(c["id"], a)

    def key(ref):
        m = REF_RE.match(ref)
        return (int(m["c1"]), int(m["v1"]), int(m["c2"] or m["c1"]), int(m["v2"] or m["v1"]))

    books = [b for b in BOOK_ORDER if b in by_book]
    sections = []
    for book in books:
        rows = []
        for ref in sorted(by_book[book], key=key):
            links = " ".join(f'<a class="chip" href="../{claim_number(i)}/#{a}">{esc(i)}</a>'
                             for i, a in sorted(by_book[book][ref].items()))
            rows.append(f"<tr><th>{esc(ref)}</th><td>{links}</td></tr>")
        sections.append(f'<section id="{slug(book)}" class="card verse-book">'
                        f'<h2>{esc(book)} <a class="more" href="../?book={slug(book)}&amp;in=answers">'
                        f'Open in workbench</a></h2>'
                        f'<table class="verse-index">{"".join(rows)}</table></section>')
    toc = "".join(f'<a class="chip" href="#{slug(b)}">{esc(b)}</a>' for b in books)
    body = f"""<h1>TaNaKh passages</h1>
<p class="lede">Every passage on this site, in the order of the TaNaKh and in Hebrew verse numbering. Each claim
link opens that claim at the passage.</p>
<p class="chips toc">{toc}</p>
{''.join(sections)}"""
    return page("Passages · Emet", body, depth=1,
                description="Every TaNaKh passage on the site, with the claims it answers.")


def about_page(doc, counts):
    body = f"""<h1>About this site</h1>
<p>Each claim has an ID, the verses it cites, and the TaNaKh passages listed against it.
It holds verse citations, not commentary.</p>
<ul>
<li>The verses a claim cites are given in the numbering of the King James Version, and quoted from it.</li>
<li>TaNaKh passages use the Hebrew verse numbering of the texts quoted, which
sometimes differ from the King James Version; where they do, the passage says so.</li>
<li>Some claims carry a <em>source check</em> in fixed wording: the claim cites no verse of the
TaNaKh; the words it quotes are not in the TaNaKh; it follows the ancient Greek translation
rather than the Hebrew; its words differ from the Hebrew; or it names the wrong book. In each
case the Hebrew text is on the page to compare.</li>
<li>Each claim also carries one or more <em>patterns</em> in fixed wording: how the claim is built, with a
link to the verse that shows it. They are drafts, charted on the <a href="../patterns/">patterns</a> page.</li>
<li>Some claims belong to a <em>line</em>: claims often raised one after another, listed in order on the
<a href="../lines/">lines</a> page. The lines are drafts too.</li>
<li>{counts['sourced']} of {counts['passages']} passages name a source, and
{counts['verified']} of {counts['passages']} have been verified against that source.
A verified passage is marked &#10003;.</li>
</ul>
<h2>The Name of God</h2>
<p>The Hebrew text on this site shows the Name of God in full, as it is written in the TaNaKh. Please treat
it with respect. If you print a page, do not throw it away with ordinary rubbish; the book has a fuller notice.</p>
<h2>The book</h2>
<p>Everything on this site is also available as a book to read or print: one claim per page, the
Hebrew and English side by side verse by verse, with contents and an index.
<a href="../{BOOK}" download>Download the book (PDF)</a>.</p>
<h2>Finding a claim</h2>
<ul>
<li>Type a claim's number after the site's address, for example <code>/42</code>.</li>
<li>See every topic and chapter at a glance on the <a href="../overview/">overview</a>.</li>
<li>On the <a href="../">front page</a>, search by number, words or verse, and filter by topic or book:
claims that cite the book, or that are answered from it. On a wide screen the claim you pick
opens in a reader beside the list.</li>
<li>Or look up a passage in the <a href="../verses/">passage index</a>.</li>
</ul>
<h2>Status</h2>
<p class="draft">{esc(doc['status_note'])}</p>
<h2>Texts quoted</h2>
<ul>
<li>English TaNaKh: <em>The Holy Scriptures According to the Masoretic Text: A New Translation</em>
(1917). Public domain.</li>
<li>Hebrew TaNaKh: <em>Tanach with Nikkud</em>. Public domain.</li>
<li>Verses cited by the claims: King James Version. Public domain.</li>
</ul>
<p>The 1917 translation is used because it is in the public domain and follows the Hebrew
verse numbering.</p>
<p>The site is self-contained: every text it quotes is stored in it, and it links to no other
website, so nothing on it can go out of date because another site changed.</p>
<h2>Privacy and safety</h2>
<p>This site is static: plain HTML pages, one stylesheet, and one short script that runs the
search and filters on the front page. It sets no cookies, collects nothing, sends nothing,
and loads nothing from any other website. Each page carries a Content Security Policy that
tells the browser to enforce this.</p>"""
    return page("About · Emet", body, depth=1, description="About the Emet site and its sources.")


def not_found_page():
    # GitHub Pages serves this page for any unknown address, at any depth, so
    # its links start from SITE_PATH instead of being relative.
    body = f"""<h1>Page not found</h1>
<p>There is no page at this address. To open a claim, put its number after the site's
address, for example <code>{SITE_PATH}42</code> for claim C-042.</p>
<p><a class="btn" href="{SITE_PATH}">See all the claims</a></p>"""
    return page("Not found · Emet", body, depth=0, description="Page not found.", up=SITE_PATH)


def alias_page(target):
    """A tiny page that forwards /042/ and /c-042/ to the real page /42/."""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="{CSP}">
<meta http-equiv="refresh" content="0; url=../{target}/">
<link rel="canonical" href="../{target}/">
<title>Emet</title>
</head>
<body><p><a href="../{target}/">Continue to claim {target}</a></p></body>
</html>
"""


# ---------------------------------------------------------------- checks

CLAIM_FIELDS = {"id", "claim", "topic", "cited", "passages", "flags", "patterns", "retired"}
PASSAGE_FIELDS = {"book", "ref", "role", "kjv", "verified", "source"}
FLAG_FIELDS = {"rework": {"kind"}, "not-in-tanakh": {"kind", "nt"}, "greek-wording": {"kind", "nt", "tanakh"},
               "words-differ": {"kind", "nt", "tanakh"}, "wrong-book": {"kind", "nt", "tanakh", "named"}}


def ranges_overlap(book_a, ref_a, book_b, ref_b):
    a, b = REF_RE.match(ref_a), REF_RE.match(ref_b)
    if book_a != book_b or not a or not b:
        return False
    def ends(m):
        c1, v1 = int(m["c1"]), int(m["v1"])
        return (c1, v1), (int(m["c2"] or c1), int(m["v2"] or v1))
    (s1, e1), (s2, e2) = ends(a), ends(b)
    return s1 <= e2 and s2 <= e1


def validate_flags(c):
    """Each flag must name verses that are really on the claim's page."""
    errors = []
    for f in c.get("flags", []):
        kind = f.get("kind")
        if kind not in FLAG_FIELDS or set(f) != FLAG_FIELDS[kind]:
            errors.append(f"{c['id']}: a flag needs exactly {FLAG_FIELDS.get(kind, 'a known kind')}: {f!r}")
            continue
        for nt in f.get("nt", []):
            m = CITE_RE.match(nt)
            if not m or not any(ranges_overlap(m["book"], m["ref"], cm["book"], cm["ref"])
                                for cm in map(CITE_RE.match, c["cited"])):
                errors.append(f"{c['id']}: flag names {nt!r}, which the claim does not cite")
        if "tanakh" in f:
            m = CITE_RE.match(f["tanakh"])
            if not m or not any(ranges_overlap(m["book"], m["ref"], p["book"], p["ref"]) for p in c["passages"]):
                errors.append(f"{c['id']}: flag names {f['tanakh']!r}, which is not among the claim's passages")
    return errors


def validate_patterns(c):
    """Each pattern must be a known kind and name a verse that is among the claim's passages."""
    errors = []
    kinds = [t.get("kind") for t in c.get("patterns", [])]
    if len(set(kinds)) != len(kinds):
        errors.append(f"{c['id']}: the same pattern is listed twice")
    for t in c.get("patterns", []):
        if set(t) != {"kind", "see"} or t["kind"] not in PATTERNS or t["kind"] in ("mismatch", "nocite"):
            errors.append(f"{c['id']}: a pattern needs exactly a known kind and a verse: {t!r}")
            continue
        m = CITE_RE.match(t["see"])
        if not m or not any(ranges_overlap(m["book"], m["ref"], p["book"], p["ref"]) for p in c["passages"]):
            errors.append(f"{c['id']}: pattern names {t['see']!r}, which is not among the claim's passages")
    return errors


def validate_lines(doc):
    """Each line is a numbered list of claims in use, with no claim twice."""
    errors, last = [], 0
    live = {c["id"] for c in doc["claims"] if not c.get("retired")}
    for line in doc.get("lines", []):
        if set(line) != {"id", "claims"} or not re.fullmatch(r"L-\d\d", str(line["id"])) or line_number(line) <= last:
            errors.append(f"a line needs exactly an id (L-01, L-02 ... in rising order) and claims: {line!r}")
            continue
        last = line_number(line)
        ids = line["claims"]
        if len(ids) < 2:
            errors.append(f"{line['id']}: a line needs two claims or more")
        if len(set(ids)) != len(ids):
            errors.append(f"{line['id']}: the same claim is listed twice")
        errors.extend(f"{line['id']}: {i} is not a claim in use" for i in ids if i not in live)
    return errors


def validate(doc, tanakh, kjv):
    errors = []
    seen = set()
    for c in doc["claims"]:
        if not re.fullmatch(r"C-\d{3}", c["id"]) or c["id"] in seen:
            errors.append(f"bad or duplicate id {c['id']!r}")
        seen.add(c["id"])
        # The site is verse citation against verse citation: a claim holds only
        # these fields, so nothing else (articles, links, commentary sources)
        # can be added to it by accident.
        extra = set(c) - CLAIM_FIELDS
        if extra:
            errors.append(f"{c['id']}: unknown field(s) {sorted(extra)}; a claim has only {sorted(CLAIM_FIELDS)}")
        if c.get("retired", True) is not True:
            errors.append(f"{c['id']}: \"retired\" can only be true; leave it out otherwise")
        if c.get("topic") not in TOPICS:
            errors.append(f"{c['id']}: topic {c.get('topic')!r} is not one of {list(TOPICS)}")
        for p in c["passages"]:
            extra = set(p) - PASSAGE_FIELDS
            if extra:
                errors.append(f"{c['id']}: passage {p.get('book')} {p.get('ref')} has unknown field(s) "
                              f"{sorted(extra)}; a passage has only {sorted(PASSAGE_FIELDS)}")
        errors.extend(validate_flags(c))
        errors.extend(validate_patterns(c))
        for cite in c["cited"]:
            m = CITE_RE.match(cite)
            if not m or cite_book(cite) not in BOOK_ORDER:
                errors.append(f"{c['id']}: cannot read citation {cite!r}")
                continue
            try:
                verse_list(m["ref"], kjv[m["book"]])
            except Exception as e:  # noqa: BLE001 - report every problem at once
                errors.append(f"{c['id']}: no KJV text for {cite!r} ({e}); run tools/fetch_texts.py")
        for p in c["passages"]:
            if p["role"] not in ROLE_ORDER:
                errors.append(f"{c['id']}: unknown role {p['role']!r}")
            if p["book"] not in BOOK_ORDER:
                errors.append(f"{c['id']}: unknown book {p['book']!r}")
            try:
                verse_list(p["ref"], {k: v["en"] for k, v in tanakh[p["book"]].items()})
            except Exception as e:  # noqa: BLE001
                errors.append(f"{c['id']}: no text for {p['book']} {p['ref']} ({e}); run tools/fetch_texts.py")
    errors.extend(validate_lines(doc))
    if errors:
        sys.exit("Data problems:\n  " + "\n  ".join(errors))


# Things no HTML page may contain.
FORBIDDEN_HTML = [
    (re.compile(r"<\s*(object|embed|base|frame|frameset|applet)\b", re.I), "an object/embed/base/frame tag"),
    (re.compile(r"\son[a-z]+\s*=", re.I), "an inline event handler (onclick= etc.)"),
    (re.compile(r"javascript:", re.I), "a javascript: link"),
    (re.compile(r"\b(href|src|action|url)=\"?(//|[a-z][a-z0-9+.-]*:)", re.I),
     "a link to, or resource from, another website (the site links only to itself)"),
    (re.compile(r"<\s*form\b(?![^>]*\baction=\"(\.\./)*(\./)?index\.html\")", re.I),
     "a form that submits anywhere but this site's front page"),
    (re.compile(r"<\s*input\b(?![^>]*\btype=\"(search|radio)\")", re.I),
     "an input other than a search box or a filter option"),
    (re.compile(r"@import|url\(\s*['\"]?(https?:)?//", re.I), "a stylesheet loading from another website"),
]

# Things the script may not do. It needs none of them to filter a list.
FORBIDDEN_JS = [
    "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "Function(",
    "setTimeout(", "setInterval(", "fetch(", "XMLHttpRequest", "WebSocket", "EventSource",
    "sendBeacon", "import(", "importScripts", "Worker(", "cookie", "localStorage",
    "sessionStorage", "indexedDB", "postMessage", "window.open", "http:", "https:",
    "srcdoc", "javascript:", "contentDocument", "contentWindow",
]


# PDF features that can run code, open files, or reach other websites. The
# book needs none of them; its only links go to its own pages.
FORBIDDEN_PDF = re.compile(rb"/(JavaScript|JS|Launch|EmbeddedFile|EmbeddedFiles|URI|OpenAction|AA|"
                           rb"SubmitForm|ImportData|RichMedia|XFA|GoToR|GoToE|Sound|Movie)(?![A-Za-z0-9+])")
PDF_STREAM = re.compile(rb"stream\r?\n.*?endstream", re.S)


def check_book(path, rel):
    """The one PDF allowed: an exact copy of book/Emet.pdf with no active content."""
    problems = []
    raw = path.read_bytes()
    if rel != BOOK or not BOOK_SRC.exists() or raw != BOOK_SRC.read_bytes():
        problems.append(f"docs/{rel}: unexpected PDF (only {BOOK}, copied from book/{BOOK}, is allowed)")
    if not raw.startswith(b"%PDF-"):
        problems.append(f"docs/{rel}: not a PDF")
    # Look at the PDF's structure, not at the compressed page and image data
    # between "stream" and "endstream", where any three bytes can occur by
    # chance. Object streams (/ObjStm) would hide structure in such data, so
    # they are refused outright.
    if b"/ObjStm" in raw:
        problems.append(f"docs/{rel}: PDF uses object streams (/ObjStm)")
    structure = PDF_STREAM.sub(b"", raw)
    for name in sorted({m.decode() for m in FORBIDDEN_PDF.findall(structure)}):
        problems.append(f"docs/{rel}: PDF contains /{name}")
    return problems


def check_output():
    problems = []
    for path in sorted(OUT.rglob("*")):
        if path.is_dir():
            continue
        rel = path.relative_to(OUT).as_posix()
        if path.suffix == ".pdf":
            problems.extend(check_book(path, rel))
            continue
        text = path.read_text("utf-8")
        if path.suffix == ".js":
            if rel not in (SCRIPT, THEME) or text != (ROOT / "site" / rel).read_text("utf-8"):
                problems.append(f"docs/{rel}: unexpected script file")
            # Check the code itself, not the comments that explain it.
            code = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
            code = re.sub(r"^\s*//.*$", "", code, flags=re.M)
            # theme.js may keep one word, "light" or "dark", in localStorage; nothing else may.
            allowed = {"localStorage"} if rel == THEME else set()
            for word in FORBIDDEN_JS:
                if word in allowed:
                    continue
                if word in code:
                    problems.append(f"docs/{rel}: script uses {word!r}")
            continue
        if path.suffix not in {".html", ".css"} and path.name != ".nojekyll":
            problems.append(f"docs/{rel}: unexpected file type")
            continue
        if path.suffix == ".html":
            if CSP not in text:
                problems.append(f"docs/{rel}: missing Content-Security-Policy")
            front = rel == "index.html"
            scripts = re.findall(r"<\s*script\b[^>]*>(?:.*?</\s*script\s*>)?", text, re.I | re.S)
            if scripts and THEME_RE.fullmatch(scripts[0]):
                scripts = scripts[1:]
            if scripts != ([SCRIPT_TAG] if front else []):
                problems.append(f"docs/{rel}: unexpected script tags {scripts!r}")
            frames = re.findall(r"<\s*iframe\b[^>]*>", text, re.I)
            if frames != ([READER_IFRAME.split("</iframe>")[0]] if front else []):
                problems.append(f"docs/{rel}: unexpected iframe tags {frames!r}")
        for pattern, what in FORBIDDEN_HTML:
            if pattern.search(text):
                problems.append(f"docs/{rel}: contains {what}")
    if problems:
        sys.exit("Safety check failed:\n  " + "\n  ".join(problems))


# ---------------------------------------------------------------- main

# Links to this site's folders ("../about/", "./", "../?book=isaiah") are
# written as links to the folder's index.html file instead. A web server such
# as GitHub Pages does that by itself, but a page opened straight from disk
# (file://) would otherwise show a directory listing.
FOLDER_LINK = re.compile(r'(\b(?:href|action)="|url=)((?:\.\./|\./)*(?:[^"?#:/]+/)*)(?=[?#"])')


def link_files(text):
    def fix(m):
        folder = m[2]
        return m[1] + folder + "index.html" if folder.endswith("/") else m[0]
    return FOLDER_LINK.sub(fix, text)


def write(rel, text):
    if rel.endswith(".html"):
        text = link_files(text)
    path = OUT / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, "utf-8")


def main():
    doc = load("claims.json")
    tanakh = load("texts/tanakh.json")
    kjv = load("texts/kjv.json")
    validate(doc, tanakh, kjv)

    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    (OUT / ".nojekyll").write_text("")  # serve files as-is, no Jekyll processing
    shutil.copy(ROOT / "site" / "style.css", OUT / "style.css")
    shutil.copy(ROOT / "site" / SCRIPT, OUT / SCRIPT)
    shutil.copy(ROOT / "site" / THEME, OUT / THEME)
    if BOOK_SRC.exists():
        shutil.copy(BOOK_SRC, OUT / BOOK)

    every = doc["claims"]
    doc = without_retired(doc)
    claims = doc["claims"]
    place = {c["id"]: i for i, c in enumerate(claims)}
    for claim in every:
        n = claim_number(claim["id"])
        if claim.get("retired"):
            write(f"{n}/index.html", retired_page(claim, in_panel=False))
            write(f"{n}/panel.html", retired_page(claim, in_panel=True))
        else:
            args = (place[claim["id"]], claims, tanakh, kjv, doc["status_note"], doc.get("lines", []))
            write(f"{n}/index.html", claim_page(*args))
            write(f"{n}/panel.html", claim_panel(*args))
        # So that /042 and /c-042 also reach /42. Only lower case: on a Mac,
        # "C-042" and "c-042" are the same folder, so git would keep just one,
        # and GitHub Pages (which is case-sensitive) would not find the other.
        # The search box still accepts C-042 in any case.
        for alias in {f"{n:03d}", claim["id"].lower()} - {str(n)}:
            write(f"{alias}/index.html", alias_page(n))

    passages = [p for c in claims for p in c["passages"]]
    counts = {"claims": len(claims), "passages": len(passages),
              "sourced": sum(1 for p in passages if p.get("source")),
              "verified": sum(1 for p in passages if p.get("verified"))}
    write("index.html", index_page(doc))
    write("welcome.html", welcome_panel(doc, counts))
    write("overview/index.html", overview_page(doc))
    write("patterns/index.html", patterns_page(doc, tanakh))
    write("lines/index.html", lines_page(doc))
    numbers = {line_number(line) for line in doc.get("lines", [])}
    for n in range(1, max(numbers, default=0) + 1):
        write(f"l{n}/index.html", line_alias_page(n, n in numbers))
    write("verses/index.html", verses_page(doc))
    write("about/index.html", about_page(doc, counts))
    write("404.html", not_found_page())

    check_output()
    print(f"Built {len(claims)} claims (full pages and reader panels) into "
          f"{OUT.relative_to(ROOT)}/ - safety check passed.")


if __name__ == "__main__":
    main()
