# Emet

A small static website to follow a debate as it happens. Each evangelical
claim has a short number. When the number is called out, the audience opens
it, for example `https://<your-site>/42`, and sees:

- the claim, in one sentence;
- the verses it cites, quoted from the King James Version;
- the TaNaKh passages listed in answer, in Hebrew and in English (JPS 1917),
  with the verses the claim cites highlighted in their context.

The site is self-contained: every text it shows is stored in it, and it links
to no other website, so nothing on it can break because another site changed.
The build refuses any link to another site.

There are 140 claims in use, numbered from C-001 to C-140, with 819 TaNaKh
passages. Every claim in use is an argument made in published evangelical
writing that cites the TaNaKh. The site names no person or organization: it
shows only the texts, the verses a claim cites and the verses listed in answer.
Every claim has answering passages. A claim whose answer is still being improved
carries the label "Answer being reworked"; none does at present.

**In a debate:** type the number after the address (`/42`, `/042` and `/c-042`
all work), or type it in any search box and press Enter.

**For research:** the front page is a workbench. Search by words or verse
(`virgin`, `Isaiah 53:5`; a verse is matched exactly, in King James or Hebrew
numbering), pick a topic or a book from the lists, and choose whether the claim *cites* that book or is *answered* from it. On a
wide screen the claim you pick opens in a reader beside the list, and the up
and down arrow keys step through the results. The whole view is kept in the
address, so it can be bookmarked or shared, for example
`/?book=isaiah&in=answers`. The overview at `/overview/` charts the claims by
topic, by chapter (those the claims cite, and those listed in answer) and by
source check, and links each to its claims. The
patterns page at `/patterns/` charts how the claims are built, and the lines
page at `/lines/` lists claims often raised one after another (`/l3` opens Line 3). On a
claim's page each cited TaNaKh verse is shown in Hebrew and JPS 1917 beside the
King James wording. There is also an index of every TaNaKh passage at
`/verses/`.

> **Status: unverified draft.** This project is a starting point, made to be
> verified, corrected and developed further by an Orthodox rabbi. The passage
> lists, labels, patterns and lines were compiled from general knowledge of the
> passages usually cited on each side. None has yet been checked against a
> rabbinic source, and nothing on the site is attributed to anyone. Anyone may
> clone it and run their own copy. To verify or correct the content in a
> browser, see [Reviewing the content](guide/reviewing.md).

For the security review, see [SECURITY.md](SECURITY.md).

## How it is put together

```
data/claims.json            the content: every claim and its passages (edit this)
data/texts/tanakh.json      Hebrew + JPS 1917 English text (downloaded, public domain)
data/texts/kjv.json         King James Version text (downloaded, public domain)
site/style.css              the one stylesheet
site/workbench.js           the front page's script: search, filters and reader
site/theme.js               the light/dark button on every page
build.py                    turns the data into the website (standard-library Python)
tools/fetch_texts.py        downloads verse text for newly added chapters
tools/build_book.py         makes the book, book/Emet.pdf
tools/review.py             a local page for adding, verifying and correcting the content
tools/renumber.py           removes retired claims and renumbers the rest
tests/                      automatic tests
guide/                      the technical guide
docs/                       the generated website; GitHub Pages serves this folder
```

The finished site is static: plain HTML and CSS plus one short, commented
script for the front page's search, filters and reader pane. It has no cookies, no tracking, and loads nothing from any
other website. Everything else works without the script.

## Quick start

You need Python 3.9 or newer, and Google Chrome or Chromium if you rebuild the
book. There is nothing to install.

```bash
python3 tools/build_book.py
```

```bash
python3 build.py
```

```bash
python3 -m unittest discover tests
```

Build the book first: the site copies it. To preview, run this and open
http://localhost:8000/:

```bash
python3 -m http.server --directory docs 8000
```

To add claims, or verify or correct the content, in a browser, run this and open
http://127.0.0.1:8770/:

```bash
python3 tools/review.py
```

## Documentation

| Read | For |
|---|---|
| [Using the site](guide/using-the-site.md) | looking up claims |
| [Editing the content](guide/content.md) | adding and changing claims and passages |
| [Reviewing and adding content](guide/reviewing.md) | adding claims and verifying passages in a browser |
| [Development](guide/development.md) | changing the code |
| [Administration](guide/administration.md) | publishing, settings, releases, backups |
| [Architecture](guide/architecture.md) | how it fits together |
| [Troubleshooting](guide/troubleshooting.md) | error messages |
| [SECURITY](SECURITY.md) | reviewing the code and published files |
| [CONTRIBUTING](CONTRIBUTING.md) | reporting mistakes and proposing changes |
| [CHANGELOG](CHANGELOG.md) | what changed |

## The content rule

Verse citations against verse citations: no commentary, articles, quoted
authorities, or links to other sites. Labels use fixed wording, and the build
refuses any field that could hold free text.

## Where the data came from

The first 188 claims and their passage lists were transcribed from the document
"Emet: Evangelical claims, the verses they cite, and the TaNaKh passages listed
in answer" (13 November 2026), and checked against that document's own index of
passages. The later claims, added passages, source-check labels, patterns and
lines were drafted afterwards from general knowledge, and are unverified like
the rest. Verse texts were downloaded by `tools/fetch_texts.py` from Sefaria
(JPS 1917 English and Hebrew, both public domain) and bible-api.com (King James
Version, public domain).
