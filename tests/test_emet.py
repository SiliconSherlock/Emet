"""Tests for the data, the site builder and its safety check.

    python3 -m unittest discover tests

Standard library only. Nothing is downloaded, and docs/ is not changed.
"""

import contextlib
import copy
import filecmp
import io
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "tools")]
sys.dont_write_bytecode = True

import build  # noqa: E402
import fetch_texts  # noqa: E402
import review  # noqa: E402

DOC = build.load("claims.json")
TANAKH = build.load("texts/tanakh.json")
KJV = build.load("texts/kjv.json")


def problems(change):
    """The message validate() stops with after change(first claim, whole document), or ''."""
    doc = copy.deepcopy(DOC)
    change(doc["claims"][0], doc)
    try:
        build.validate(doc, TANAKH, KJV)
    except SystemExit as stop:
        return str(stop)
    return ""


class Data(unittest.TestCase):
    def test_data_is_valid(self):
        build.validate(DOC, TANAKH, KJV)

    def test_numbers_run_without_gaps(self):
        self.assertEqual([c["id"] for c in DOC["claims"]],
                         [f"C-{n:03d}" for n in range(1, len(DOC["claims"]) + 1)])

    def test_every_claim_has_an_answer(self):
        # A claim marked "rework" may have no answer yet: its page says so.
        for c in DOC["claims"]:
            if any(f["kind"] == "rework" for f in c.get("flags", [])):
                continue
            self.assertTrue(any(p["role"] != "cited" for p in c["passages"]), c["id"])

    def test_no_passage_is_listed_twice(self):
        for c in DOC["claims"]:
            refs = [(p["book"], p["ref"]) for p in c["passages"]]
            self.assertEqual(len(refs), len(set(refs)), c["id"])

    def test_verified_passages_name_a_source(self):
        for c in DOC["claims"]:
            for p in c["passages"]:
                self.assertEqual(bool(p["verified"]), bool(p["source"]), f'{c["id"]} {p["book"]} {p["ref"]}')

    def test_hebrew_and_english_have_the_same_verses(self):
        for book, chapters in TANAKH.items():
            for number, chapter in chapters.items():
                self.assertEqual(len(chapter["he"]), len(chapter["en"]), f"{book} {number}")
                self.assertTrue(all(v.strip() for v in chapter["he"]), f"{book} {number}")

    def test_text_fixes_are_applied(self):
        for book, chapter, verse, wrong, right in fetch_texts.JPS_FIXES:
            stored = TANAKH.get(book, {}).get(str(chapter))
            if stored:
                self.assertIn(right, stored["en"][verse - 1], f"{book} {chapter}:{verse}")


class Renumber(unittest.TestCase):
    def test_renumber_closes_gaps_and_follows_lines(self):
        import renumber
        doc = copy.deepcopy(DOC)
        line_claims = {i for l in doc["lines"] for i in l["claims"]}
        gone = next(c for c in doc["claims"] if c["id"] not in line_claims)
        gone["retired"] = True
        old_line = [next(c["claim"] for c in doc["claims"] if c["id"] == i) for i in doc["lines"][-1]["claims"]]
        new, retired, ids = renumber.renumber(doc)
        self.assertEqual([c["id"] for c in new["claims"]],
                         [f"C-{n:03d}" for n in range(1, len(DOC["claims"]))])
        self.assertEqual([r["id"] for r in retired], [gone["id"]])
        self.assertEqual([l["id"] for l in new["lines"]], [f"L-{n:02d}" for n in range(1, len(new["lines"]) + 1)])
        by_id = {c["id"]: c["claim"] for c in new["claims"]}
        self.assertEqual([by_id[i] for i in new["lines"][-1]["claims"]], old_line)
        build.validate(new, TANAKH, KJV)


class Retired(unittest.TestCase):
    def test_retired_claims_are_left_out(self):
        doc = copy.deepcopy(DOC)
        in_a_line = {i for line in doc["lines"] for i in line["claims"]}
        gone = next(c for c in doc["claims"] if c["id"] not in in_a_line and not c.get("retired"))
        gone["retired"] = True
        build.validate(doc, TANAKH, KJV)
        left = build.without_retired(doc)
        self.assertNotIn(gone["id"], [c["id"] for c in left["claims"]])
        self.assertNotIn(gone["claim"], build.index_page(left))
        self.assertNotIn(gone["id"], build.verses_page(left))
        self.assertIn("not in use", build.retired_page(gone, in_panel=False))

    def test_retired_can_only_be_true(self):
        self.assertIn("retired", problems(lambda c, d: c.update(retired=False)))


class Lines(unittest.TestCase):
    def test_bad_lines_are_refused(self):
        first = lambda d: d["lines"][0]
        self.assertIn("not a claim in use", problems(lambda c, d: first(d)["claims"].append("C-999")))
        self.assertIn("twice", problems(lambda c, d: first(d)["claims"].append(first(d)["claims"][0])))
        self.assertIn("exactly", problems(lambda c, d: first(d).update(note="an explanation")))
        self.assertIn("two claims", problems(lambda c, d: first(d).update(claims=first(d)["claims"][:1])))
        retire = lambda c, d: [x for x in d["claims"] if x["id"] == first(d)["claims"][0]][0].update(retired=True)
        self.assertIn("not a claim in use", problems(retire))

    def test_a_claim_page_shows_its_place(self):
        doc = build.without_retired(DOC)
        line = next(l for l in doc["lines"] if len(l["claims"]) >= 3)
        i = [c["id"] for c in doc["claims"]].index(line["claims"][1])
        page = build.claim_page(i, doc["claims"], TANAKH, KJV, doc["status_note"], doc["lines"])
        self.assertIn(f"Step 2 of {len(line['claims'])}.", page)
        self.assertIn(line["claims"][0], page)
        self.assertIn(line["claims"][2], page)


class ReviewTool(unittest.TestCase):
    def edit(self, change):
        claim = copy.deepcopy(DOC["claims"][0])
        change(claim)
        return review.apply_edit(DOC, claim["id"], claim, TANAKH, KJV)

    def test_a_verified_passage_is_saved_with_its_source(self):
        doc, errors = self.edit(lambda c: c["passages"][0].update(verified=True, source="  A book, p. 1 "))
        self.assertEqual(errors, [])
        self.assertEqual(doc["claims"][0]["passages"][0]["source"], "A book, p. 1")
        self.assertFalse(DOC["claims"][0]["passages"][0]["verified"], "the original must not change")
        build.validate(doc, TANAKH, KJV)

    def test_bad_edits_are_refused(self):
        self.assertIn("no source", self.edit(lambda c: c["passages"][0].update(verified=True))[1][0])
        self.assertIn("no wording", self.edit(lambda c: c.update(claim="  "))[1][0])
        self.assertIn("twice", self.edit(lambda c: c["passages"].append(dict(c["passages"][0])))[1][0])
        missing = {"book": "Isaiah", "ref": "99:1", "role": "reply"}
        self.assertIn("no text", self.edit(lambda c: c["passages"].append(missing))[1][0])
        self.assertIn("topic", self.edit(lambda c: c.update(topic="nonsense"))[1][0])

    def test_a_new_claim_takes_the_next_number(self):
        claim = copy.deepcopy(DOC["claims"][0])
        doc, errors = review.apply_edit(DOC, review.NEW, {**claim, "id": "C-001", "commentary": "x"}, TANAKH, KJV)
        self.assertEqual(errors, [])
        self.assertEqual(len(doc["claims"]), len(DOC["claims"]) + 1)
        self.assertEqual(doc["claims"][-1]["id"], review.next_id(DOC))
        self.assertNotIn("commentary", doc["claims"][-1])
        build.validate(doc, TANAKH, KJV)
        only_cited = {**claim, "passages": [p for p in claim["passages"] if p["role"] == "cited"]}
        self.assertIn("answering passage", review.apply_edit(DOC, review.NEW, only_cited, TANAKH, KJV)[1][0])

    def test_lines_are_renumbered_and_checked(self):
        ids = [c["id"] for c in DOC["claims"] if not c.get("retired")][:3]
        doc, errors = review.apply_lines(DOC, [{"id": "L-09", "claims": ids, "name": "x"}, {"claims": ids[:2]}])
        self.assertEqual(errors, [])
        self.assertEqual(doc["lines"], [{"id": "L-01", "claims": ids}, {"id": "L-02", "claims": ids[:2]}])
        self.assertIn("two claims", review.apply_lines(DOC, [{"claims": ids[:1]}])[1][0])
        self.assertIn("not a claim", review.apply_lines(DOC, [{"claims": ["C-999", ids[0]]}])[1][0])

    def test_the_site_preview_stays_inside_docs(self):
        self.assertEqual(review.site_file("/style.css"), review.SITE / "style.css")
        self.assertIsNone(review.site_file("/../data/claims.json"))
        self.assertIsNone(review.site_file("/../build.py"))

    def test_free_text_cannot_be_added(self):
        doc, errors = self.edit(lambda c: c.update(commentary="an explanation"))
        self.assertEqual(errors, [])
        self.assertNotIn("commentary", doc["claims"][0])

    def test_only_the_review_page_may_save(self):
        ours = {"X-Emet-Review": "1", "Content-Type": "application/json; charset=utf-8"}
        self.assertTrue(review.may_change(ours))
        self.assertFalse(review.may_change({"Content-Type": "application/json"}))
        self.assertFalse(review.may_change({"X-Emet-Review": "1", "Content-Type": "text/plain"}))


class Rework(unittest.TestCase):
    def test_rework_label(self):
        doc = copy.deepcopy(build.without_retired(DOC))
        i = 0
        doc["claims"][i].setdefault("flags", []).append({"kind": "rework"})
        page = build.claim_page(i, doc["claims"], TANAKH, KJV, doc["status_note"], doc["lines"])
        self.assertIn("Answer being reworked", page)
        self.assertNotIn("mismatch", build.pattern_kinds({**doc["claims"][i], "flags": [{"kind": "rework"}]}))
        self.assertIn("exactly", problems(lambda c, d: c.update(flags=[{"kind": "rework", "note": "x"}])))


class BadDataIsRefused(unittest.TestCase):
    def test_free_text(self):
        self.assertIn("unknown field", problems(lambda c, d: c.update(note="an explanation")))
        self.assertIn("unknown field", problems(lambda c, d: c["passages"][0].update(comment="an explanation")))

    def test_unknown_topic(self):
        self.assertIn("topic", problems(lambda c, d: c.update(topic="nonsense")))

    def test_duplicate_number(self):
        self.assertIn("duplicate", problems(lambda c, d: d["claims"][1].update(id=c["id"])))

    def test_verse_that_does_not_exist(self):
        self.assertIn("no text", problems(lambda c, d: c["passages"][0].update(ref="7:99")))
        self.assertIn("citation", problems(lambda c, d: c.update(cited=["Nowhere 1:1"])))

    def test_flag_for_a_verse_not_on_the_page(self):
        flag = {"kind": "words-differ", "nt": ["Romans 1:1"], "tanakh": "Isaiah 7:14"}
        self.assertIn("does not cite", problems(lambda c, d: c.update(flags=[flag])))

    def test_patterns(self):
        def with_patterns(*tags):
            return problems(lambda c, d: c.update(patterns=list(tags)))
        self.assertIn("known kind", with_patterns({"kind": "nonsense", "see": "Isaiah 7:14"}))
        self.assertIn("known kind", with_patterns({"kind": "own", "see": "Isaiah 7:16", "note": "text"}))
        self.assertIn("not among", with_patterns({"kind": "own", "see": "Ruth 1:1"}))
        self.assertIn("twice", with_patterns(*[{"kind": "own", "see": "Isaiah 7:16"}] * 2))


class Output(unittest.TestCase):
    def build_into(self, folder):
        with mock.patch.object(build, "OUT", Path(folder) / "docs"), contextlib.redirect_stdout(io.StringIO()):
            build.main()
        return Path(folder) / "docs"

    def test_docs_are_exactly_what_the_build_makes(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as folder:
            made = self.build_into(folder)
            want = sorted(p.relative_to(made) for p in made.rglob("*") if p.is_file())
            have = sorted(p.relative_to(ROOT / "docs") for p in (ROOT / "docs").rglob("*")
                          if p.is_file() and p.name != ".DS_Store")
            self.assertEqual(want, have, "docs/ is out of date: run python3 build.py")
            _, differ, errors = filecmp.cmpfiles(made, ROOT / "docs", [str(p) for p in want], shallow=False)
            self.assertEqual((differ, errors), ([], []), "docs/ is out of date: run python3 build.py")

    def test_text_is_escaped(self):
        claims = copy.deepcopy(DOC["claims"])
        claims[0]["claim"] = "<script>alert(1)</script>"
        page = build.claim_page(0, claims, TANAKH, KJV, DOC["status_note"])
        self.assertNotIn("<script>alert", page)
        self.assertIn("&lt;script&gt;", page)

    def test_safety_check(self):
        good = f'<!doctype html><meta http-equiv="Content-Security-Policy" content="{build.CSP}">'
        bad = {
            "a script": good + "<script>x</script>",
            "a frame": good + '<iframe src="x.html"></iframe>',
            "an event handler": good + '<p onclick="x()">',
            "a link to another site": good + '<a href="https://example.org/">',
            "a protocol-relative link": good + '<a href="//example.org/">',
            "a javascript: link": good + '<a href="javascript:x()">',
            "a form to another site": good + '<form action="https://example.org/">',
            "a missing policy": "<!doctype html><p>hello",
        }
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(build, "OUT", Path(folder)):
            file = Path(folder) / "x.html"
            file.write_text(good, "utf-8")
            build.check_output()
            for what, text in bad.items():
                file.write_text(text, "utf-8")
                with self.subTest(what), self.assertRaises(SystemExit):
                    build.check_output()
            file.write_text(good, "utf-8")
            for name in ("extra.js", "picture.svg", "other.pdf"):
                extra = Path(folder) / name
                extra.write_text("x", "utf-8")
                with self.subTest(name), self.assertRaises(SystemExit):
                    build.check_output()
                extra.unlink()


class Texts(unittest.TestCase):
    def test_tidy(self):
        self.assertEqual(fetch_texts.tidy("’Hear ye. ."), "‘Hear ye.")
        once = fetch_texts.tidy("our fathers’houses")
        self.assertEqual(fetch_texts.tidy(once), once)


if __name__ == "__main__":
    unittest.main()
