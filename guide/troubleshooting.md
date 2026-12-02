# Troubleshooting

| Message or symptom | Cause and fix |
|---|---|
| `no text for … run tools/fetch_texts.py` | a chapter has not been downloaded. Run it |
| `no KJV text for …` | the same, or the citation uses Hebrew numbering. `cited` is King James numbering |
| `cannot read citation` / `Cannot read passage` | misspelled book or reference. Use `1 Samuel` in `cited` and `Samuel I` in `passages` |
| `unknown field(s)` | a claim or passage has a field that is not allowed. There is no free text |
| `topic … is not one of` | use a key of `TOPICS` in `build.py` |
| `flag names …, which the claim does not cite` | `nt` must be among the claim's `cited` |
| `pattern names …, which is not among the claim's passages` | `see` must be on the page, in Hebrew numbering |
| `a line needs exactly an id … and claims` | a line has an extra field, or its `id` is not `L-01`, `L-02` … in rising order |
| `L-03: C-042 is not a claim in use` | the line names a claim that is retired or does not exist. Take it out of the line |
| `"retired" can only be true` | remove the `retired` line to bring a claim back; do not set it to `false` |
| review page: `Not saved: … marked verified but names no source` | type the source the passage was checked against, or untick Verified |
| review page: `The review server did not answer` | `tools/review.py` has stopped. Start it again; unsaved changes on the page are kept until you reload |
| review page: `Refused: the request did not come from the review page` | something other than the page tried to save. Reload the page |
| `Address already in use` when starting the review page | it is already running, or another program uses the port. Try `--port 8771` |
| `JSONDecodeError` | a comma or quotation mark in `claims.json`; the message gives the line |
| `Safety check failed` | the page or file named breaks a rule in [SECURITY.md](../SECURITY.md). Fix the cause |
| `unexpected PDF` | rebuild with `python3 build.py` |
| `PDF contains /…` | the book has a feature that is not allowed, for example a link to a website |
| `Google Chrome or Chromium is needed` | install Chrome, or build the book on another computer |
| `Could not find the page of …` | Chrome wrote its bookmarks differently. Try again, or update Chrome |
| the book has old content | run `build_book.py`, then `build.py`, in that order |
| contents pages show `000` | the second pass did not finish. Run `build_book.py` again |
| the tests say `docs/` is out of date | run `python3 build.py` and commit the result |
| `fetch_texts.py` fails or stops | a source is down or asking for fewer requests. Wait and run it again: it continues where it stopped |
| the site did not change after a push | wait a few minutes and reload; look at the Actions tab and Settings → Pages |
| `/C-042` is not found | addresses are case-sensitive. Use `/42` or `/c-042` |
| the not-found page has no styling | `SITE_PATH` in `build.py` does not match the address |
| Hebrew fonts differ in the book | the fonts in `site/book.css` are the Mac's; other systems use substitutes |
| push refused, mentioning `workflow` | the sign-in used by git may not change `.github/workflows/`. Sign in again and allow the `workflow` scope |
