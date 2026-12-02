#!/usr/bin/env python3
"""Build the Emet book as a PDF, from the same data as the website.

    python3 tools/build_book.py

Writes  book/emet-book.html   the print layout (intermediate file)
        book/Emet.pdf         the book, rendered by Google Chrome (headless)

Uses only the Python standard library, plus a local copy of Google Chrome or
Chromium to turn the HTML into a PDF. Nothing is downloaded. The stylesheet is
site/book.css.
"""

import datetime
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import build  # noqa: E402  (the website builder: data loading, checks, helpers)
from build import esc, verse_list, claim_number, CITE_RE, ROLE_ORDER  # noqa: E402

OUT = ROOT / "book"
HTML = OUT / "emet-book.html"
PDF = OUT / "Emet.pdf"
CSS = ROOT / "site" / "book.css"

ROLE_HEADING = {
    "cited": "The verse the claim cites",
    "context": "The verse in its context",
    "reply": "Other TaNaKh passages",
}

# Sections after the claims: heading (also the PDF bookmark) and anchor.
BACK_MATTER = [("Overview", "overview"), ("Lines", "lines"), ("Patterns", "patterns"), ("Index of TaNaKh passages", "index")]

CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    "google-chrome", "google-chrome-stable", "chromium", "chromium-browser",
]


def anchor(claim):
    return f"c{claim_number(claim['id'])}"


# ---------------------------------------------------------------- claim pages

def kjv_quote(cite, kjv):
    m = CITE_RE.match(cite)
    chapters = kjv[m["book"]]
    verses = verse_list(m["ref"], chapters)
    multi = len({c for c, _ in verses}) > 1
    body = " ".join(f'<sup>{esc(f"{c}:{v}" if multi else v)}</sup>{esc(chapters[str(c)][v - 1])}'
                    for c, v in verses)
    return f'<div class="kjv"><p class="ref">{esc(cite)} <span class="ed">KJV</span></p><p>{body}</p></div>'


def passage(p, tanakh, highlight):
    book, ref = p["book"], p["ref"]
    chapters = tanakh[book]
    verses = verse_list(ref, {c: t["en"] for c, t in chapters.items()})
    multi = len({c for c, _ in verses}) > 1
    rows = []
    for c, v in verses:
        label = f"{c}:{v}" if multi else str(v)
        cls = ' class="hl"' if (c, v) in highlight else ""
        rows.append(f'<tr{cls}><th>{esc(label)}</th>'
                    f'<td class="en">{esc(chapters[str(c)]["en"][v - 1])}</td>'
                    f'<td class="he" lang="he" dir="rtl">{esc(chapters[str(c)]["he"][v - 1])}</td></tr>')
    kjv = f' <span class="kjvnum">KJV {esc(p["kjv"])}</span>' if p.get("kjv") else ""
    ok = ' <span class="verified">&#10003; verified</span>' if p.get("verified") else ""
    return (f'<div class="passage {p["role"]}"><p class="ref">{esc(book)} {esc(ref)}{kjv}{ok}</p>'
            f'<table class="verses">{"".join(rows)}</table></div>')


def claim_section(claim, tanakh, kjv, lines=()):
    passages = sorted(claim["passages"], key=lambda p: ROLE_ORDER[p["role"]])
    highlight = {}
    for p in passages:
        if p["role"] == "cited":
            chapters = {c: t["en"] for c, t in tanakh[p["book"]].items()}
            highlight.setdefault(p["book"], set()).update(verse_list(p["ref"], chapters))

    flags = build.claim_flags(claim)
    check = ""
    if flags:
        items = "".join(
            f'<li><strong>{esc(build.FLAG_SHORT[f["kind"]])}.</strong> '
            + esc(build.flag_text(f))
            + "</li>" for f in flags)
        check = f'<ul class="check">{items}</ul>'

    see = {t["kind"]: t["see"] for t in claim.get("patterns", [])}
    patterns = "".join(
        f'<li><strong>{esc(build.PATTERNS[k][0])}.</strong> '
        f'{esc(build.PATTERNS[k][1].format(see=see.get(k, "")))}</li>' for k in build.pattern_kinds(claim))
    if patterns:
        patterns = f'<p class="side">Patterns (draft)</p><ul class="patterns">{patterns}</ul>'

    steps = "".join(
        f'<li><strong>Line {build.line_number(line)}.</strong> Step {k + 1} of {len(line["claims"])}.'
        + (f' Before it: {esc(line["claims"][k - 1])}.' if k else "")
        + (f' After it: {esc(line["claims"][k + 1])}.' if k + 1 < len(line["claims"]) else "") + "</li>"
        for line, k in build.claim_lines(claim, lines))
    if steps:
        steps = f'<p class="side">Lines (draft)</p><ul class="patterns">{steps}</ul>'

    groups = []
    for role in ROLE_ORDER:
        these = [p for p in passages if p["role"] == role]
        if these:
            groups.append(f'<p class="role {role}">{esc(ROLE_HEADING[role])}</p>' + "".join(
                passage(p, tanakh, set() if role == "cited" else highlight.get(p["book"], set()))
                for p in these))

    return f"""<section class="claim" style="page: {anchor(claim)}">
<div class="claim-head"><h2 class="claim-id" id="{anchor(claim)}">{esc(claim['id'])}</h2>
<p class="claim-kind">Evangelical claim &middot; {esc(build.TOPICS[claim['topic']])}</p>
<p class="claim-text">{esc(claim['claim'])}</p></div>
{check}
{patterns}
{steps}
<p class="side">The claim cites</p>
{''.join(kjv_quote(c, kjv) for c in claim['cited'])}
<p class="side">The TaNaKh</p>
{''.join(groups)}
</section>"""


# ---------------------------------------------------------------- front and back matter

def front_matter(doc, counts, today):
    return f"""<section class="cover">
<p class="cover-he" lang="he" dir="rtl">אמת</p>
<h1>Emet</h1>
<p class="cover-sub">{esc(doc['subtitle'])}</p>
<p class="cover-count">{counts['claims']} claims &middot; {counts['passages']} TaNaKh passages</p>
<p class="cover-edition">Draft edition &middot; {esc(today)}</p>
<p class="cover-name">This book contains the Name of God in Hebrew. Please treat it with respect.</p>
</section>

<section class="front">
<aside class="divine-name">
<h2>The Name of God</h2>
<p>The Hebrew text in this book prints the Name of God in full, as it is written in the TaNaKh.
Please treat the printed pages with respect: do not throw them away with ordinary rubbish or take
them into a bathroom. When they are worn out, give them to a synagogue for burial with other worn
holy writings (genizah).</p>
</aside>
<h2>How to read this book</h2>
<p>Each claim has its own page, numbered C-001 to {doc['claims'][-1]['id']}. A number that is missing
belongs to a claim that is not in use. On it are:</p>
<ol>
<li><strong>The evangelical claim</strong>, in one sentence, as it is usually made.</li>
<li><strong>A source check</strong>, where it applies, in fixed wording: the claim cites no verse of
the TaNaKh; the words it quotes are not in the TaNaKh; it follows the ancient Greek translation
rather than the Hebrew; its words differ from the Hebrew; or it names the wrong book.</li>
<li><strong>Patterns</strong>, in fixed wording: how the claim is built, with the verse that shows it.
They are drafts, sorted by judgement. A table of them follows the claims.</li>
<li><strong>Lines</strong>, where the claim is one of several often raised in order: its place in the
line, and the claims before and after it. They are drafts. The lines follow the claims.</li>
<li><strong>The claim cites</strong>: the verses given for the claim, quoted from the King James
Version in its own numbering.</li>
<li><strong>The TaNaKh</strong>: the passages listed in answer, verse by verse, with the English of
the 1917 English translation beside the Hebrew. They are grouped as the
verse the claim cites, that verse in its context, and other TaNaKh passages. In a passage of
context, the verse the claim cites is shaded.</li>
</ol>
<p>The book gives citations, not commentary. Verse numbers for the TaNaKh follow the Hebrew text;
where the King James Version numbers a verse differently, its number is given beside the
reference. After the claims come an overview (the claims by topic, by chapter and by source check), the lines,
the patterns, and an index of every TaNaKh passage by book.</p>
<h2>Status of this edition</h2>
<p class="status">{esc(doc['status_note'])}</p>
<p>{counts['verified']} of {counts['passages']} passages have been verified. A verified passage is
marked &#10003;.</p>
<h2>Texts quoted</h2>
<ul>
<li>Hebrew: <em>Tanach with Nikkud</em>. Public domain.</li>
<li>English of the TaNaKh: <em>The Holy Scriptures According to the Masoretic Text: A New
Translation</em>, 1917. Public domain.</li>
<li>Verses cited by the claims: King James Version. Public domain.</li>
</ul>
</section>"""


def running_heads(claims):
    return "\n".join(f'@page {anchor(c)} {{ @top-right {{ content: "{c["id"]}"; }} }}' for c in claims)


def contents(claims, pages):
    # Page numbers come from a first rendering of the PDF; "000" holds their place.
    items = "".join(f'<li><a href="#{anchor(c)}"><span class="toc-id">{esc(c["id"])}</span>'
                    f'<span class="toc-text">{esc(c["claim"])}</span><span class="toc-fill"></span>'
                    f'<span class="toc-page">{pages.get(c["id"], "000")}</span></a></li>' for c in claims)
    items += "".join(f'<li><a href="#{where}"><span class="toc-text">{esc(title)}</span><span class="toc-fill"></span>'
                     f'<span class="toc-page">{pages.get(title, "000")}</span></a></li>' for title, where in BACK_MATTER)
    return f'<section class="contents"><h2>Contents</h2><ol class="toc">{items}</ol></section>'


def ids(claims):
    """Claim numbers as links to their pages."""
    return ", ".join(f'<a href="#{anchor(c)}">{esc(c["id"])}</a>' for c in claims)


def bars(rows):
    """A bar chart: [(label, count)] or [(label, count, note)]; the note (HTML) goes under the bar."""
    most = max(row[1] for row in rows)
    out = ""
    for label, count, *note in rows:
        out += (f'<tr><th>{esc(label)}</th><td class="bar"><div style="width: {100 * count / most:.1f}%"></div></td>'
                f'<td class="num">{count}</td></tr>')
        if note and note[0]:
            out += f'<tr class="note"><td colspan="3">{note[0]}</td></tr>'
    return f'<table class="pt-bars">{out}</table>'


def shares(rows):
    """Bars out of their own total: [(label, part, whole)]."""
    return '<table class="pt-bars">' + "".join(
        f'<tr><th>{esc(label)}</th><td class="bar track"><div style="width: {100 * part / whole:.1f}%"></div></td>'
        f'<td class="num">{part} of {whole}</td></tr>' for label, part, whole in rows) + "</table>"


def chapter_map(claims, word):
    """Chapters shaded by the number of claims with a passage there; as on the website."""
    count = {}
    for c in claims:
        for book, chapter in build.role_chapters(c, build.CHAPTER_MAPS[word]):
            count.setdefault(book, {}).setdefault(chapter, 0)
            count[book][chapter] += 1
    rows = "".join(
        f'<tr><th>{esc(b)}</th><td>'
        + "".join(f'<span class="ch s{build.shade(n)}">{ch}</span>' for ch, n in sorted(count[b].items()))
        + "</td></tr>" for b in build.BOOK_ORDER if b in count)
    key = "".join(f'<span class="ch s{i}"></span> {label} &nbsp; ' for i, (_, label) in enumerate(build.SHADES, 1))
    return f'<p class="pt-means">Claims per chapter: {key}</p><table class="ch-map">{rows}</table>'


def overview_section(claims):
    """The claims by topic, by chapter and by source check, with the claim numbers behind each."""
    topics = bars([(label, len(build.topic_claims(claims, t)), ids(build.topic_claims(claims, t)))
                   for t, label in build.TOPICS.items()])
    checks = []
    for kind, label in build.FLAG_SHORT.items():
        if kind == "rework":
            continue
        these = [c for c in claims if any(f["kind"] == kind for f in build.claim_flags(c))]
        if these:
            checks.append((label, len(these), ids(these)))
    nt = [(b, sum(1 for c in claims if b in build.cited_books(c))) for b in build.BOOK_GROUPS[3][1]]
    nt = sorted((row for row in nt if row[1]), key=lambda row: -row[1])
    return f"""<section class="pt"><h2 id="overview">Overview</h2>
<p class="status">The {len(claims)} claims by topic, by chapter and by source check. Under a bar are the
numbers of its claims.</p>
<h3>Claims by topic</h3>
{topics}
<h3 class="pt-break">Chapters the claims cite</h3>
<p class="pt-means">TaNaKh chapters holding a verse that a claim cites. Hebrew chapter numbers.</p>
{chapter_map(claims, "cites")}
<h3 class="pt-break">Chapters listed in answer</h3>
<p class="pt-means">Chapters holding a verse&#x2019;s context or another passage listed against a claim.</p>
{chapter_map(claims, "answer")}
<h3 class="pt-break">Claims by source check</h3>
<p class="pt-means">A claim can carry more than one.</p>
{bars(checks)}
<h3>Claims by New Testament book cited</h3>
{bars(nt)}
</section>"""


def lines_section(doc):
    """The lines: claims often raised one after another, each in its order."""
    by = {c["id"]: c for c in doc["claims"]}
    parts = "".join(
        f'<div class="ln-list"><h3>Line {build.line_number(line)}</h3><ol>'
        + "".join(f'<li><a href="#{anchor(by[i])}"><strong>{esc(i)}</strong> {esc(by[i]["claim"])}</a></li>'
                  for i in line["claims"]) + "</ol></div>" for line in doc.get("lines", []))
    return f"""<section class="pt"><h2 id="lines">Lines</h2>
<p class="status">Draft. Claims often raised one after another, in the order they tend to come. The lines
were ordered by judgement, not from a record of debates. A line ends where no next claim usually follows.</p>
{parts}</section>"""


def patterns_section(claims, tanakh):
    """The patterns: what each points to, how many claims have it, which, and by topic."""
    kinds, number = build.ranked_patterns(claims)
    letter = {k: chr(65 + i) for i, k in enumerate(kinds)}
    fig = build.pattern_figures(claims, tanakh)
    kind_bars = bars([(f"{letter[k]}. {build.PATTERNS[k][0]}", number[k]) for k in kinds])
    tiles = "".join(f'<td><strong>{part} of {whole}</strong>{esc(text)}</td>' for part, whole, text in fig["tiles"])
    answers = bars([(f"{b} {ch}", len(found), ids([c for c in claims if c["id"] in found]))
                    for (b, ch), found in fig["answers"]])
    rows = ""
    for t, label in build.TOPICS.items():
        these = build.topic_claims(claims, t)
        counts = [sum(1 for c in these if k in build.pattern_kinds(c)) for k in kinds]
        rows += (f'<tr><th>{esc(label)}</th>'
                 + "".join(f'<td class="p{build.share_level(n, len(these))}">{n}</td>' if n else "<td></td>"
                           for n in counts) + f'<td class="pt-total">{len(these)}</td></tr>')
    lists = "".join(
        f'<div class="pt-list"><h3>{letter[k]}. {esc(build.PATTERNS[k][0])}</h3>'
        f'<p class="pt-means">{esc(build.PATTERNS[k][1].format(see="the verse named on the claim’s page"))}</p><p>'
        + ", ".join(f'<a href="#{anchor(c)}">{esc(c["id"])}</a>' for c in claims if k in build.pattern_kinds(c))
        + "</p></div>" for k in kinds)
    return f"""<section class="pt"><h2 id="patterns">Patterns</h2>
<p class="status">Draft. The patterns were sorted by judgement and have not been checked by a rabbi. A claim can
have several. The counts describe the claims in this book, not how often they are used.</p>
<table class="pt-tiles"><tr>{tiles}</tr></table>
<h3>Claims by pattern</h3>
{kind_bars}
<h3 class="pt-break">Patterns by topic</h3>
<p class="pt-means">Each number is a count of claims; the shade shows its share of the topic&#x2019;s claims
(under a quarter, a quarter, half, three quarters or more). The last column is the number of claims in the topic.</p>
<table class="pt-map"><tr><th></th>{"".join(f"<td>{letter[k]}</td>" for k in kinds)}<td>All</td></tr>{rows}</table>
<h3 class="pt-break">Claims with each pattern</h3>
{lists}
<h3 class="pt-break">TaNaKh verses each claim rests on</h3>
{bars(fig["verses"])}
<h3>New Testament passages with a source-check label</h3>
<p class="pt-means">Of the passages cited, in books cited five times or more. Not every passage cited is a quotation.</p>
{shares(fig["labelled"])}
<h3>TaNaKh books cited</h3>
<p class="pt-means">Claims that cite the book, for books cited by three claims or more.</p>
{bars(fig["books"])}
<h3 class="pt-break">Answers used most</h3>
<p class="pt-means">Chapters listed under &#x201c;Other TaNaKh passages&#x201d;, by number of claims.</p>
{answers}</section>"""


def passage_index(claims):
    by_book = {}
    for c in claims:
        for p in c["passages"]:
            by_book.setdefault(p["book"], {}).setdefault(p["ref"], set()).add(c["id"])

    def key(ref):
        m = build.REF_RE.match(ref)
        return (int(m["c1"]), int(m["v1"]), int(m["c2"] or m["c1"]), int(m["v2"] or m["v1"]))

    parts = []
    for book in [b for b in build.BOOK_ORDER if b in by_book]:
        rows = "".join(
            f'<li><span class="ix-ref">{esc(ref)}</span> '
            + ", ".join(f'<a href="#c{claim_number(i)}">{esc(i)}</a>' for i in sorted(by_book[book][ref]))
            + "</li>" for ref in sorted(by_book[book], key=key))
        parts.append(f'<div class="ix-book"><h3>{esc(book)}</h3><ul>{rows}</ul></div>')
    return f'<section class="index"><h2 id="index">Index of TaNaKh passages</h2><div class="ix">{"".join(parts)}</div></section>'


# ---------------------------------------------------------------- main

def bookmark_pages(pdf):
    """{bookmark title: page number} from a PDF written by Chrome.

    Chrome writes plain (uncompressed) objects: each bookmark has a /Title and a
    /Dest pointing at a page object, and the page tree lists pages in order.
    """
    raw = pdf.read_bytes()
    objects = {int(n): body for n, body in re.findall(rb"(?m)^(\d+) 0 obj\s*(.*?)\s*endobj", raw, re.S)}
    root = int(re.search(rb"/Root (\d+) 0 R", raw)[1])
    order = []

    def walk(num):
        body = objects[num]
        kids = re.search(rb"/Kids \[([^\]]*)\]", body)
        if kids and b"/Type /Pages" in body:
            for kid in re.findall(rb"(\d+) 0 R", kids[1]):
                walk(int(kid))
        else:
            order.append(num)

    walk(int(re.search(rb"/Pages (\d+) 0 R", objects[root])[1]))
    page_of = {num: i + 1 for i, num in enumerate(order)}
    out = {}
    for title, dest in re.findall(rb"/Title \(([^)]*)\)\s*/Dest \[(\d+) 0 R", raw):
        out.setdefault(title.decode("latin-1"), page_of.get(int(dest)))
    return out


def render(chrome):
    subprocess.run([chrome, "--headless=new", "--disable-gpu", "--no-first-run",
                    f"--user-data-dir={OUT / '.chrome-profile'}",
                    "--no-pdf-header-footer", "--generate-pdf-document-outline",
                    f"--print-to-pdf={PDF}", HTML.as_uri()],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.rmtree(OUT / ".chrome-profile", ignore_errors=True)


def find_chrome():
    for candidate in CHROME_CANDIDATES:
        path = shutil.which(candidate) or (candidate if Path(candidate).exists() else None)
        if path:
            return path
    sys.exit("Google Chrome or Chromium is needed to make the PDF; book/emet-book.html was written.")


def main():
    doc = build.load("claims.json")
    tanakh = build.load("texts/tanakh.json")
    kjv = build.load("texts/kjv.json")
    build.validate(doc, tanakh, kjv)
    doc = build.without_retired(doc)
    claims = doc["claims"]
    passages = [p for c in claims for p in c["passages"]]
    counts = {"claims": len(claims), "passages": len(passages),
              "verified": sum(1 for p in passages if p.get("verified"))}
    today = datetime.date.today().strftime("%-d %B %Y")

    OUT.mkdir(exist_ok=True)
    shutil.copy(CSS, OUT / "book.css")
    chrome = find_chrome()
    pages = {}
    for _ in range(2):  # first pass finds the page numbers, second prints them
        write_html(doc, counts, today, claims, tanakh, kjv, pages)
        render(chrome)
        pages = bookmark_pages(PDF)
    missing = [t for t in [c["id"] for c in claims] + [t for t, _ in BACK_MATTER] if t not in pages]
    if missing:
        sys.exit(f"Could not find the page of {missing[:5]} in the PDF outline.")
    print(f"Wrote {PDF.relative_to(ROOT)} ({PDF.stat().st_size // 1024} KB): "
          f"{counts['claims']} claims, {counts['passages']} passages, {len(order_pages(PDF))} pages.")


def order_pages(pdf):
    return re.findall(rb"/Type /Page\b", pdf.read_bytes())


def write_html(doc, counts, today, claims, tanakh, kjv, pages):
    HTML.write_text(f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<title>Emet: {esc(doc['subtitle'])}</title>
<link rel="stylesheet" href="book.css">
<style>
/* Each claim has a named page style, so its number runs at the top of every page it fills. */
{running_heads(claims)}
</style>
</head>
<body>
{front_matter(doc, counts, today)}
{contents(claims, pages)}
{''.join(claim_section(c, tanakh, kjv, doc.get('lines', [])) for c in claims)}
{overview_section(claims)}
{lines_section(doc)}
{patterns_section(claims, tanakh)}
{passage_index(claims)}
</body>
</html>
""", "utf-8")


if __name__ == "__main__":
    main()
