# Reviewing the content

The review page lets a reviewer go through every claim in a browser, mark each
passage as verified, and correct anything that is wrong. What they save goes
straight into `data/claims.json`.

## Start it

You need Python 3.9 or newer and a copy of the repository.

```bash
python3 tools/review.py
```

Open <http://127.0.0.1:8770/>. Stop it with Ctrl+C. Nothing is installed, and
the page works without an internet connection (downloading new verse text is
the one thing that needs one).

> **There is no sign-in.** Anyone who can reach the page can change the content.
> It listens only on your own computer. `--host` makes it reachable from other
> computers: do that only on a network you trust, and never on the open internet.

## Review a claim

The list on the left shows each claim and how many of its passages are verified
(`2/5`). Choose one. For each passage you see the Hebrew and the JPS 1917 English.

| To | Do this |
|---|---|
| verify a passage | tick **Verified** and type the **source** it was checked against |
| verify all of a claim's passages | type the source once and choose **Mark every passage verified** |
| correct a reference | change the book or chapter:verse (Hebrew numbering) |
| remove or add a passage | **Remove**, or **Add a passage** |
| change how a passage is shown | **Shown as**: the verse cited, its context, or another passage |
| correct the wording, topic or citations | edit them at the top |
| remove a source-check label or pattern | **Remove** beside it |
| take a claim out of use | tick **Retired** (first remove it from any line) |
| leave a remark for the maintainer | **Reviewer's note** |

Then **Save**, or **Save and open the next unfinished claim**.

A save is refused, with the reason, if it would break a rule: a passage marked
verified with no source, a verse that does not exist, the same passage twice,
or a retired claim still in a line. Nothing is written when a save is refused.

There is deliberately nowhere to write commentary. A source is where a passage
was checked (a book and page, for example), not an explanation. The note is for
the maintainer and is never shown on the site or in the book, but it is a file
in the repository (`data/review-notes.json`), so it is public if the repository is.

## New verses

A passage from a chapter the project has not used before shows no text. Choose
**Download missing verse text**, which runs `tools/fetch_texts.py`.

## Publish what was reviewed

**Rebuild the website** runs `build.py`. To publish, rebuild the book as well,
run the tests, and commit, as in [Editing the content](content.md):

```bash
python3 tools/build_book.py
```

```bash
python3 build.py
```

```bash
python3 -m unittest discover tests
```

Verified passages then show a ✓ and their source on the site and in the book.

## Working on a copy

To try it without touching the real data:

```bash
python3 tools/review.py --claims /path/to/a/copy/claims.json
```

## Several reviewers

Each reviewer works in their own copy of the repository and sends their changes
as a pull request. The tool has no accounts and does not merge two people's
work: if two people save to the same running copy, the later save of a claim wins.

## Not in the page yet

Lines, new claims and new source-check labels are still edited in
`data/claims.json` by hand; see [Editing the content](content.md).
