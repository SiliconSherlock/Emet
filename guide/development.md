# Development

## Set up

You need git, Python 3.9 or newer, and Google Chrome or Chromium (for the book
only). There is nothing to install.

```bash
git clone https://github.com/SiliconSherlock/Emet.git
```

```bash
cd Emet
```

```bash
python3 build.py
```

```bash
python3 -m unittest discover tests
```

Straight after cloning, the build should leave `git status` clean.

## Preview

```bash
python3 -m http.server --directory docs 8000
```

Open <http://localhost:8000/>. Run `python3 build.py` after each change and
reload. Opening `docs/index.html` directly also works, except the short `/42`
addresses.

## Make a change

```bash
git switch -c my-change
```

1. Edit `data/`, `site/`, `build.py` or `tools/`. Never edit `docs/` or
   `data/texts/` by hand.
2. Rebuild: the book first if claims, texts, `site/book.css` or
   `tools/build_book.py` changed, then the site.
3. Run the tests, and look at the pages you changed on a wide screen, at phone
   width, and in dark mode.
4. Commit the source **and** the rebuilt `docs/` (and `book/Emet.pdf`) together.
5. Add a line to [CHANGELOG.md](../CHANGELOG.md).

## Common tasks

| Task | Where |
|---|---|
| add a topic | `TOPICS` in `build.py` |
| add a source-check label | `FLAG_TEXT`, `FLAG_SHORT`, `FLAG_FIELDS` in `build.py` |
| add or change a line | `lines` in `data/claims.json`; see [content.md](content.md#lines) |
| add a pattern | `PATTERNS` in `build.py`; list it in [content.md](content.md) |
| add a page | a `…_page()` function and a `write(…)` line in `main()`; a link in `page()` |
| change colours or layout | the variables at the top of `site/style.css`, which has a light and a dark set |
| change search | `site/workbench.js`; what it searches is written by `search_text()` and `refs_attr()` |
| change the review page | `tools/review.py` (server and checks) and `tools/review/` (the page) |
| change the book's layout | `site/book.css` and `tools/build_book.py` |
| add a chart | the website's in `build.py`; give the book the same in `tools/build_book.py`, sharing the counting (see `pattern_figures`) |

## Rules for code

- **Python:** standard library only. Text from the data goes through `esc()`
  before it reaches a page.
- **HTML:** no inline styles, scripts or event handlers on the website. The
  policy blocks them and the build refuses them. The book's layout file is not
  published, so it may use inline styles.
- **JavaScript on the website:** one file, no libraries, no network or storage,
  never `innerHTML`. `FORBIDDEN_JS` in `build.py` lists what is refused.
- **The review page** (`tools/review/`) is separate and not published. Its
  script talks only to `tools/review.py` on the same computer, and also never
  uses `innerHTML`. Every save must go through `apply_edit()`, which runs the
  build's own checks.
- **Links:** only to this site's own pages.
- **The safety check** may be made stricter. Loosening it needs a reason in the
  commit and a change to [SECURITY.md](../SECURITY.md).
- **Keep it readable.** A reviewer should be able to read every line.

## Tests

```bash
python3 -m unittest discover -v tests
```

They check that the data is valid, that bad data, lines and review edits are
refused, that retired claims are left out, that text is escaped, that the
safety check catches what it should, and that `docs/` is exactly what
`build.py` produces. GitHub runs them on every push and pull
request (`.github/workflows/check.yml`). They do not open a browser or rebuild
the book: check those by eye.

## Browser checks before publishing

- [ ] search by number, word and verse; topic and book filters
- [ ] open claims in the reader; Back and Forward
- [ ] a claim page with long passages (6) and one with several labels (216)
- [ ] Overview and Patterns: choose a bar and a number
- [ ] Lines: `/l3`, and Before and After on a claim in a line (210)
- [ ] a retired claim's address (97) shows its notice
- [ ] the review page: open a claim, save a change on a copy (`--claims`)
- [ ] phone width and dark mode
- [ ] Chrome, Safari and Firefox
- [ ] the book opens, and its contents page numbers are right
