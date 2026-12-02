# Changelog

What changed, newest first. Dates are year-month-day.

## 2026-12-02

- A light/dark button in the header of every page. The site still follows the device's
  setting until the button is pressed; after that, the choice is kept in this browser.
- The review page can now do the whole job in a browser, on your own computer: add a new
  claim with the verses it cites and the passages listed in answer, add source-check labels,
  edit the lines, and rebuild the book and website and run the tests with one button. Verse
  text appears as a reference is typed, downloading the chapter if needed, and the rebuilt
  website can be opened from the page before publishing.
- Audit of how each claim is built. 42 answering passages added to 26 claims (among them the
  two kings of Isaiah 7, the prophet who gives a sign in Deuteronomy 13, "thou art man, and
  not God" in Ezekiel 28, repentance in exile in Deuteronomy 4 and Ezekiel 33, and "beside Me
  there is no saviour"), checked by blind grading; 23 others that were drafted did not pass
  and were left out. New pattern "Tense of a verb changed" (C-010, C-121, C-126). Two more
  source checks, "Words differ from the Hebrew": C-016 (Acts 3:23) and C-071 (Hebrews 9:20).
  There are now 819 passages.
- The manna claim (C-064) now has an answer: Deuteronomy 8:1-3, the TaNaKh's own statement of
  what the manna taught. No claim is marked "Answer being reworked" any more.
- Third attempt at the last four claims marked "Answer being reworked". C-036, C-088 and
  C-120 now have answers; C-064 (the manna) is still so marked, with no answering passage.
- Lines rebuilt: 15 lines (L-01 to L-15), ordered by judgement. Line 1 is Isaiah 53; then
  blood and atonement, sin, the Law, the birth, Psalm 22 and the passion psalms, the passion
  week and the rising, a divine Messiah, the Trinity, God seen and the angel, the timetable,
  the forerunner, the new covenant, the son of David, and Israel's unbelief. Old Lines 1 to 3
  are now Lines 2 to 4.
- Second attempt at the 18 claims still marked "Answer being reworked", checked by blind
  grading. 14 now have answers; four are still so marked (C-036, C-064, C-088, C-120), and
  C-036 and C-064 have no answering passage yet.
- Answers reworked for the other 49 claims marked "Answer being reworked" (sin and atonement,
  types and pictures, Ezekiel 36 and 37, Isaiah 6, 11, 25, 29, 45 and 52, Job, Joel, Psalms 23,
  45 and 89, and others), checked by blind grading. Ten are still so marked (C-036, C-064,
  C-083, C-088, C-096, C-098, C-106, C-113, C-131, C-134); C-036 and C-064 have no answering
  passage yet. 18 claims in all are now so marked.
- Answers reworked for 21 claims on the Trinity and on God seen in human form (plural words
  for God, 'us', 'one' in Deuteronomy 6:4, the Angel of the LORD, Genesis 18 and 19, Isaiah 48
  and 63, Zechariah 2, Hosea 1, Proverbs 30), checked by blind grading. Three (C-078, C-092,
  C-120) are still marked "Answer being reworked". 57 claims are now so marked.
- Answers reworked for 36 claims on the most often cited prophecies (Psalms 2, 16, 22, 110
  and 118; Isaiah 7, 9, 40, 42 and 61; Jeremiah 31; Daniel 9; Micah 5; Zechariah 9, 11 and 12;
  Malachi 3; Genesis 12, 22 and 49; Exodus 12; Deuteronomy 18), checked by blind grading.
  Five (C-002, C-007, C-016, C-055, C-090) are still marked "Answer being reworked".
  75 claims are now so marked. Unused chapters removed from the stored texts.
- **Claims renumbered.** The 132 retired claims were taken out of the data, and the 140 in
  use renumbered C-001 to C-140 in their old order; lines renumbered L-01 to L-03. Every
  address changed: old links and older copies of the book point to different claims.
  New tool `tools/renumber.py` does this.
- Isaiah 53 answers reworked for nine claims (now C-005, C-097, C-052, C-048, C-049, C-050,
  C-051, C-053, C-043): passages whose own words bear on the claim, checked by blind grading.
  One (C-051, burial "with the rich") is still marked "Answer being reworked".
- The site and book name no person or organization, only the texts. Text sources are named by
  title alone.
- Narrowed to arguments found in one set of published evangelical articles.
  34 retired claims they make were brought back and 32 new claims added (C-241 to C-272), all
  labelled "Answer being reworked". 55 claims they do not make were retired. 140 claims in use.
  Lines 2 and 12 withdrawn; Line 10 shortened.
- A claim marked "Answer being reworked" may have no answering passage yet.
- Every claim matching a published list of evangelical arguments brought back, labelled "Answer being reworked": 59 claims. New claim C-240 (Ruth 4,
  the kinsman-redeemer). 129 claims in use.
- The project narrowed to the 69 claims whose verses answer them clearly on their own;
  the other 109 still in use were taken off until reworked. 346 passages remain. Lines that
  kept fewer than two claims are withdrawn.
- 53 claims taken off the site and book until their passages are reworked: a check of
  every passage found they did not argue clearly against the claim. 178 claims remain.
- Those claims removed from the lines; Line 8 is withdrawn.
- 61 answering passages removed from claims still in use: the same check found they only
  shared a topic or words with the claim, or could be quoted for it. 797 passages remain.

## 2026-12-01

- The book has an Overview section (claims by topic with their numbers, the two chapter
  maps, source checks, New Testament books), the rest of the pattern charts, and each
  claim's topic.
- Charts: separate maps of the chapters claims cite and the chapters listed in answer;
  the pattern grid names its columns and is shaded by share of each topic; legends
  merged into the charts; meters on the headline figures.
- A review tool, `tools/review.py`: a local page for verifying and correcting the content.
- Lines: twelve draft lists of claims often raised one after another, on the site
  (`/lines/`, `/l1` …), on claim pages and in the book.
- Context added to 24 claims, and nine more source-check labels.
- A notice about the Name of God on the About page.
- Eight claims retired: C-097, C-104, C-197, C-202, C-204, C-208, C-215, C-227.

## 2026-11-30

- The book shows each claim's patterns, with a patterns section after the claims.
- The menu stays in the same place on every page.
- Technical guide, tests, automatic checks and standard repository files.
- 48 new claims (C-192 to C-239) and more answers: 239 claims, 1,091 passages.
- Topics, exact verse search, the Overview page, and the wordings side by side.
- Patterns page and draft pattern tags.
- 30 more source-check labels.
- Everything always shows: no Show/Hide controls.
- Typing slips in the JPS 1917 text fixed.
- Back and Forward keep the reader, list and address together.
- Styled not-found page.

## 2026-11-29

- Notice about the Name of God in the book.

## 2026-11-22

- Claims are labelled as evangelical claims; the data holds only verses.

## 2026-11-14

- First version: the site, the front-page workbench, source checks and the book.
