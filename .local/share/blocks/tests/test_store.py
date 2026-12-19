"""Tests for the parts that decide what an agent sees: validation and the transcript.

    python3 -m unittest discover -s tests -v
"""
import json
import os
import sys
import tempfile
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import schema                                                     # noqa: E402
import store                                                      # noqa: E402

QUESTIONS = {
    "id": "q", "title": "Questions",
    "blocks": [{"type": "deck", "id": "deck", "cards": [
        {"id": "scope", "q": "Replace it?", "answer": "yesno"},
        {"id": "urgency", "q": "How urgent?", "answer": "rating", "max": 5},
        {"id": "storage", "q": "Where?", "answer": "choice", "options": ["Postgres", "Redis"]},
        {"id": "edge", "q": "Anything else?", "answer": "text"},
    ]}],
}


class ValidationTest(unittest.TestCase):
    def test_good_spec_passes(self):
        self.assertEqual(schema.validate(QUESTIONS), [])

    def test_unknown_block_is_named_with_alternatives(self):
        errors = schema.validate({"id": "a", "title": "A", "blocks": [{"type": "chart"}]})
        self.assertEqual(len(errors), 1)
        self.assertIn("unknown type 'chart'", errors[0])
        self.assertIn("deck", errors[0])

    def test_missing_required_field_explains_itself(self):
        errors = schema.validate({"id": "a", "title": "A", "blocks": [{"type": "doc"}]})
        self.assertEqual(len(errors), 1)
        self.assertIn("markdown", errors[0])

    def test_deck_card_problems_are_specific(self):
        bad = {"id": "a", "title": "A", "blocks": [{"type": "deck", "cards": [
            {"q": "no id"}, {"id": "x", "q": "?"}, {"id": "x", "q": "again"},
            {"id": "y", "q": "?", "answer": "stars"}, {"id": "z", "q": "?", "answer": "choice"},
        ]}]}
        errors = schema.validate(bad)
        joined = "\n".join(errors)
        self.assertIn("id is required", joined)
        self.assertIn("duplicate id 'x'", joined)
        self.assertIn("answer must be yesno, rating, choice or text", joined)
        self.assertIn("needs a non-empty options list", joined)

    def test_empty_blocks_rejected(self):
        self.assertTrue(any("blocks" in e for e in schema.validate({"id": "a", "title": "A", "blocks": []})))

    def test_catalogue_is_json_safe_and_documented(self):
        catalogue = schema.catalogue()
        self.assertEqual(set(catalogue), set(schema.BLOCKS))
        for name, entry in catalogue.items():
            self.assertTrue(entry["doc"], name)
            self.assertIn("example", entry)
        json.dumps(catalogue)
        self.assertIn("deck", schema.render_catalogue())


class TranscriptTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = store.APPS
        store.APPS = self.tmp
        self.write_spec(QUESTIONS)

    def tearDown(self):
        store.APPS = self.saved

    def write_spec(self, spec):
        store.save_spec("q", spec)

    def answer(self, anchor, value, block="deck"):
        store.append_event("q", {"kind": "answer", "block": block, "anchor": anchor, "value": value})

    def test_answers_appear_in_spec_order_not_arrival_order(self):
        self.answer("edge", "ship friday")
        self.answer("scope", True)
        lines = store.transcript("q").splitlines()
        deck = [line.split()[0] for line in lines[2:]]
        self.assertEqual(deck, ["scope", "edge"])

    def test_skip_is_shown_not_hidden(self):
        for anchor, value in (("scope", True), ("urgency", 3), ("storage", "Redis")):
            self.answer(anchor, value)
        self.answer("edge", None)                       # skip
        text = store.transcript("q")
        self.assertIn("4/4 answered", text)
        self.assertIn("(skipped)", text)
        self.assertIn("4 answers", text)

    def test_last_answer_wins_after_a_revision(self):
        self.answer("scope", True)
        self.answer("scope", False)
        scope = [line for line in store.transcript("q").splitlines() if line.strip().startswith("scope")]
        self.assertEqual(scope[0].split()[-1], "no")

    def test_comment_keeps_anchor_label_and_text(self):
        store.append_event("q", {"kind": "comment", "block": "guide",
                                 "anchor": "why-retries", "label": "Why retries",
                                 "text": "who pages us?"})
        text = store.transcript("q")
        self.assertIn("guide/why-retries (Why retries): who pages us?", text)
        self.assertIn("1 comment", text)

    def test_submit_marks_the_session_and_sets_the_time(self):
        self.answer("scope", True)
        store.append_event("q", {"kind": "submit", "ts": time.mktime((2026, 1, 2, 9, 5, 0, 0, 0, -1))})
        data = store.session("q")
        self.assertTrue(data["submitted"])
        self.assertIn("09:05", store.transcript("q"))
        self.assertTrue(store.submitted(store.read_events("q")))

    def test_torn_line_does_not_hide_earlier_events(self):
        self.answer("scope", True)
        with open(store.events_path("q"), "a", encoding="utf-8") as fh:
            fh.write('{"kind": "answer", "block": "deck", "anch')   # killed mid-write
        self.assertEqual(len(store.read_events("q")), 1)

    def test_missing_app_says_how_to_create_it(self):
        with self.assertRaises(FileNotFoundError) as caught:
            store.load_spec("nope")
        self.assertIn("blocks new nope", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
