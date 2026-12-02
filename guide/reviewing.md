# Reviewing and adding content

The review page lets you work on the content in a browser: add a claim, the
verses it cites and the TaNaKh passages listed in answer; mark passages as
verified; correct anything that is wrong; and arrange the lines. What you save
goes straight into `data/claims.json`.

It runs only on your own computer. The published website stays a set of static
pages: it changes only when you rebuild, commit and push.

## Start it

You need Python 3.9 or newer and a copy of the repository.

```bash
python3 tools/review.py
```

Open <http://127.0.0.1:8770/>. Stop it with Ctrl+C. Nothing is installed, and
the page works without an internet connection (downloading new verse text is
the one thing that needs one).

## Add a claim

1. Choose **New claim**.
2. Type the claim in one sentence, as it is usually made, and choose its topic.
3. Type the verses it cites, one per line, with King James names and numbering
   (`Matthew 1:22-23`, `Isaiah 7:14`, `Psalms 22:16`). Their King James words
   appear below when you leave the box.
4. Under **TaNaKh passages**, add each passage: choose the book and type the
   chapter and verse in Hebrew numbering. The Hebrew and the 1917 English appear
   when you leave the box, so you can read what you chose. Set **Shown as**:
   - *The verse the claim cites*: the TaNaKh verse itself, as the Hebrew has it;
   - *Read it in context*: the verses around it;
   - *Other TaNaKh passages*: passages from elsewhere listed in answer.
5. Optionally add a source-check label or patterns (below).
6. **Save**. The claim takes the next number; a number is never reused.

A claim needs at least one answering passage. Text from a chapter the project
has not used before is downloaded as you type the reference, which needs an
internet connection.

### Source-check labels

**Add a source-check label**, then choose the label, tick which of the claim's
New Testament citations it is about, and choose the TaNaKh passage. The wording
shown on the site is fixed; you choose only the verses.

| Label | Use when |
|---|---|
| Not in the TaNaKh | the words quoted are not in the TaNaKh |
| Follows the Greek, not the Hebrew | the quotation follows the Greek |
| Differs from the Hebrew | its words differ from the Hebrew |
| Names the wrong book | it names the wrong book |
| Answer being reworked | its passages do not yet answer it on their own |

### Patterns

**Add a pattern**, choose the kind, and type the verse that shows it, which must
be among the claim's passages (`Isaiah 7:16`).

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
| add or remove a source-check label or pattern | **Add …**, or **Remove** beside it |
| take a claim out of use | tick **Retired** (first remove it from any line) |
| see the claim as published | **See C-042 as on the website** (as last rebuilt) |
| leave a remark for the maintainer | **Reviewer's note** |

Then **Save**, or **Save and open the next unfinished claim**.

A save is refused, with the reason, if it would break a rule: a passage marked
verified with no source, a verse that does not exist, the same passage twice,
or a retired claim still in a line. Nothing is written when a save is refused.

There is deliberately nowhere to write commentary. A source is where a passage
was checked (a book and page, for example), not an explanation. The note is for
the maintainer and is never shown on the site or in the book, but it is a file
in the repository (`data/review-notes.json`), so it is public if the repository is.

## Lines

Choose **Lines**. Each line lists its claims in order. Add a claim by its
number, move claims and lines up or down, remove them, or **Add a line**; then
**Save the lines**. Lines are numbered L-01, L-02 … in the order shown, and a
line needs two claims or more.

## New verses

Verse text is downloaded as you type a reference. **Download missing verse
text** does the same for everything already saved (it runs
`tools/fetch_texts.py`).

## See the result and publish

**Rebuild the website** runs `build.py`; **Open the rebuilt website** then shows
the whole site, as it will be published, from your own computer.

**Rebuild book and website, run tests** does everything needed before
publishing: it makes the book (this needs Google Chrome or Chromium), makes the
website, and runs the tests. It takes a minute or two and says "Ready to commit"
when all three pass. Then publish by committing and pushing:

```bash
git add -A
```

```bash
git commit -m "Describe what you changed"
```

```bash
git push
```

Nothing reaches the published site until you push. Verified passages then show
a ✓ and their source on the site and in the book.

## Working on a copy

To try it without touching the real data:

```bash
python3 tools/review.py --claims /path/to/a/copy/claims.json
```

## Several reviewers

Each reviewer works in their own copy of the repository and sends their changes
as a pull request. The tool has no accounts and does not merge two people's
work: if two people save to the same running copy, the later save of a claim wins.

## Not in the page

The status notices, the topics and the pattern kinds are changed in the files;
see [Editing the content](content.md).
