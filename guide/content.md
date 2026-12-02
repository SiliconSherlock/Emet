# Editing the content

All content is in one file, `data/claims.json`. This guide edits it by hand; to verify
or correct passages in a browser instead, see [Reviewing the content](reviewing.md). You need Python 3.9 or newer;
the book also needs Google Chrome or Chromium.

## The content rule

Verse citations against verse citations. Nothing else.

- No commentary, articles, or explanations on the TaNaKh side.
- No links to other websites.
- Nobody is quoted or named as an authority.
- Labels use fixed wording from `build.py`. There is no field for free text, and
  the build refuses unknown fields.

## The normal sequence

```bash
python3 tools/fetch_texts.py
```

```bash
python3 tools/build_book.py
```

```bash
python3 build.py
```

```bash
python3 -m unittest discover tests
```

| Step | What it does | When you can skip it |
|---|---|---|
| `fetch_texts.py` | downloads chapters not yet in `data/texts/` | you added no new chapter |
| `build_book.py` | makes `book/Emet.pdf` | never, if claims, passages or texts changed |
| `build.py` | makes the website in `docs/` and copies the book into it | never |
| tests | check the data, the code and that `docs/` is current | never |

**The order matters.** `build.py` copies whatever book exists, so an old book is
published if you skip `build_book.py`. Run `build_book.py` first.

## Add a claim

Add an object at the end of `claims`, with the next number:

```json
{
  "id": "C-141",
  "claim": "Isaiah 7:14 foretells that the Messiah would be born of a virgin.",
  "topic": "birth",
  "cited": ["Matthew 1:22-23", "Isaiah 7:14"],
  "flags": [
    { "kind": "greek-wording", "nt": ["Matthew 1:23"], "tanakh": "Isaiah 7:14" }
  ],
  "patterns": [
    { "kind": "own", "see": "Isaiah 7:16" }
  ],
  "passages": [
    { "book": "Isaiah", "ref": "7:14", "role": "cited", "verified": false, "source": null },
    { "book": "Isaiah", "ref": "7:10-16", "role": "context", "verified": false, "source": null },
    { "book": "Isaiah", "ref": "8:3-4", "role": "reply", "verified": false, "source": null }
  ]
}
```

| Field | Rules |
|---|---|
| `id` | `C-` and three digits, unique. Never reuse or renumber: people share the addresses |
| `claim` | one sentence, as it is usually made. Words in quotation marks must match the King James |
| `retired` | only `true`, and only on a claim no longer in use; see below |
| `topic` | a key of `TOPICS` in `build.py` |
| `cited` | King James book names and numbering: `1 Samuel 2:1`, `Psalms 22:16` |
| `flags` | optional; see below |
| `patterns` | optional, at most one of each kind; see below |
| `passages` | at least one passage that is not `cited` |

### A passage

| Field | Rules |
|---|---|
| `book` | `Isaiah`, `Psalms`, `Samuel I`, `Kings II`, `Chronicles I` … |
| `ref` | **Hebrew numbering of the texts quoted** (as on Sefaria): `7:14`, `7:10-16`, `52:13-53:12` |
| `role` | `cited` (the verse the claim cites), `context` (the verses around it), `reply` (other passages) |
| `kjv` | only when the King James number differs, for example `"5:2"` for Micah 5:1 |
| `verified`, `source` | `false` and `null` until someone has checked it; then `true` and where it was checked |

Numbering differs most in Psalms (a psalm's heading is often verse 1 in
Hebrew), Joel, Malachi, and at some chapter breaks. Some printed editions' numbering
also differs from these texts in Jeremiah 31 and Joshua 21.

### Source-check labels (`flags`)

| `kind` | Fields | Use when |
|---|---|---|
| `not-in-tanakh` | `nt` | the words quoted are not in the TaNaKh |
| `greek-wording` | `nt`, `tanakh` | the quotation follows the Greek, not the Hebrew |
| `words-differ` | `nt`, `tanakh` | its words differ from the Hebrew |
| `wrong-book` | `nt`, `named`, `tanakh` | it names the wrong book |
| `rework` | (none) | its passages do not yet answer it fully on their own; shown as "Answer being reworked" |

`nt` is a list drawn from the claim's own citations; `tanakh` must be among its
passages. "No TaNaKh verse cited" is added by the build.

### Patterns

Each has a `kind` from `PATTERNS` in `build.py` and a `see`: the verse that shows
it, in Hebrew numbering, from the claim's own passages. `mismatch` and `nocite`
are added by the build. Patterns are judgements; choose the one the verse shows
most plainly.

| `kind` | Shown as |
|---|---|
| `leftout` | Nearby words left out |
| `shared` | Same words used of others |
| `other` | Other passages passed over |
| `part` | Part of a prophecy taken |
| `named` | A name is given |
| `own` | Its own time or speaker |
| `wording` | Rests on a translation |
| `word` | Rests on one word or its form |
| `tense` | Tense of a verb changed |
| `sign` | Story or ritual read as a sign |
| `some` | Some made into all |

## Lines

A line is a list of claims often raised one after another, in order. Lines are
at the top of `data/claims.json`, one per row:

```json
"lines": [
  { "id": "L-01", "claims": ["C-005", "C-097", "C-048"] }
]
```

| Rule | |
|---|---|
| `id` | `L-` and two digits, in rising order. `/l3` opens Line 3; `tools/renumber.py` renumbers lines too |
| `claims` | two or more claims in use, each once, in the order they tend to come |
| ending | end a line where no next claim usually follows |

A claim may be in more than one line. A line has no name and no text of its
own. Before retiring a claim, take it out of its lines: the build refuses a
line that holds a retired claim.

## Mark a passage verified

```json
"verified": true, "source": "Title of the book, vol. 1, ch. 3"
```

Do this only when a person has checked that passage against that source. The
passage then shows a ✓, and the totals on the About page and in the book go up.

The review page does this in a browser, with no file editing: see
[Reviewing the content](reviewing.md).

## Retire a claim

Numbers are addresses, so do not delete a claim. Add one line to it:

```json
"retired": true,
```

It then leaves the lists, search, charts, counts and book. Its address shows a
short notice. Remove the line to bring it back.

## Renumber

To take retired claims out of the data and close the gaps in the numbering:

```sh
python3 tools/renumber.py --retired-to ../retired-claims.json --map-to ../renumber-map.json
```

Claims in use become C-001, C-002 ... in their present order; lines become
L-01, L-02 ...; lines and review notes follow. The retired claims go to the
file you name, with their old numbers. Every address changes, so add an entry
to `CHANGELOG.md`, then rebuild the book and the site.

## Change the status notices

`status_note` in `data/claims.json` is the yellow notice on every claim. The
footer's "Unverified draft" line is in `page()` in `build.py`, and the book's
"Draft edition" is in `tools/build_book.py` and `site/book.css`. Change them
together.

## Fix a typing slip in the JPS text

The JPS text is Sefaria's copy. Do not edit `data/texts/tanakh.json`: add the
verse and the exact words to `JPS_FIXES` in `tools/fetch_texts.py` and run it, so
that a new download keeps the fix. Check a printed JPS 1917 first. Never change
the Hebrew.
