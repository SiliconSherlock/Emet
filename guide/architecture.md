# Architecture

## Overview

```mermaid
flowchart LR
  S[Sefaria and bible-api.com] -->|fetch_texts.py, by hand| T[data/texts]
  C[data/claims.json] --> B[build.py]
  T --> B
  W[site/style.css and workbench.js] --> B
  C --> K[tools/build_book.py]
  T --> K
  R[tools/review.py, on the reviewer's computer] -->|checked saves| C
  K -->|Chrome, headless| P[book/Emet.pdf]
  P --> B
  B -->|validate, write, safety check| D[docs/]
  D -->|GitHub Pages| V[the website]
```

The website has no server, database, package manager or framework. (The review
page runs a small server, but only on the reviewer's own computer.) The only
dependencies are Python's standard library and, for the book, Chrome.

## Files

| Path | What it is | Edited by |
|---|---|---|
| `data/claims.json` | every claim, passage, label, pattern and line | hand, or the review page |
| `data/review-notes.json` | reviewers' notes, if any; never shown on the site or in the book | the review page |
| `data/texts/tanakh.json` | Hebrew and JPS 1917 by book and chapter | `fetch_texts.py` |
| `data/texts/kjv.json` | King James by book and chapter | `fetch_texts.py` |
| `build.py` | checks the data, writes the site, checks the output | hand |
| `site/style.css` | the website's stylesheet | hand |
| `site/workbench.js` | the front page's script: search, filters and reader | hand |
| `site/theme.js` | the light/dark button in every page's header; keeps the choice in the browser | hand |
| `site/book.css` | the book's stylesheet | hand |
| `tools/fetch_texts.py` | downloads verse text; the only code that uses the network | hand |
| `tools/build_book.py` | lays out the book and prints it with Chrome | hand |
| `tools/review.py`, `tools/review/` | a local page for verifying and correcting the content; not published | hand |
| `tools/renumber.py` | removes retired claims and renumbers the rest from 1 | hand |
| `tools/review_list.py` | writes a private checklist to `research/` | hand |
| `tests/` | automatic tests | hand |
| `book/Emet.pdf` | the book, kept in the repository | `build_book.py` |
| `docs/` | the website, kept in the repository | `build.py` |
| `research/` | private notes, **not** kept in the repository | hand |

## What `build.py` does

1. **Loads** the three data files.
2. **Validates** (`validate`): fields, topics, references, that every text is
   present, that labels and patterns name verses on the claim's own page, and
   that lines hold only claims in use. Retired claims are then set aside.
3. **Deletes and rewrites `docs/`.** For each claim: a page (`/42/`), the same
   without the header for the reader (`/42/panel.html`), and forwarding pages
   (`/042/`, `/c-042/`); for a retired claim, a short notice at its address.
   Then the front page, overview, patterns, lines (with `/l1/` … forwarding
   pages), passage index, about and not-found pages.
4. **Checks the output** (`check_output`): the safety rules in
   [SECURITY.md](../SECURITY.md). Any problem stops the build with an error.

The output depends only on the data and code, so the same commit always gives
the same `docs/`. The tests rely on this. The book is different: it prints its
date, and its layout depends on Chrome and the fonts installed.

## Why it is this way

- **Static and self-contained**, so it is easy to audit and cannot break because
  another site changed.
- **Generated files are committed**, so GitHub Pages serves them with no build
  step and a reviewer can read exactly what is published.
- **A strict Content Security Policy** on every page allows no inline script or
  style and no network requests. That is why chart bars are SVG `<rect>`
  elements and why the script keeps state in the address.
- **Fixed wording for labels**, so commentary cannot be added by accident.
