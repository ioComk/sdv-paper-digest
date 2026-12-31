import unittest
from copy import deepcopy
from jsonschema import ValidationError
from scripts.digest import ROOT, read, select, markdown, VALIDATOR, SCHEMA


class DigestTests(unittest.TestCase):
    def setUp(self):
        self.report = read(ROOT / "examples/report.json")
        self.p = self.report["papers"][0]

    def test_example(self):
        VALIDATOR.check_schema(SCHEMA)
        expected = (ROOT / "examples/report.md").read_text("utf8").strip()
        self.assertEqual(markdown(select(self.report)), expected)

    def test_six_questions_per_paper(self):
        other = deepcopy(self.p)
        other.update(title="Other", paper_id="arxiv:9901.12345")
        self.report.update(searched=2, papers=[self.p, other])
        text = markdown(select(self.report))
        questions = ["どんなもの？","先行研究と比べてどこがすごい？","技術や手法のキモはどこ？","どうやって有効だと検証した？","議論はある？","次に読むべき論文は？"]
        expected = [f"### {i}. {q}" for i, q in enumerate(questions, 1)]
        sections = text.split("\n## ")[1:]
        self.assertEqual(len(sections), 2)
        for section in sections:
            headings = [line for line in section.splitlines() if line.startswith("### ")]
            self.assertEqual(headings[:6], expected)
            self.assertIn("AIの考察", headings[6])
            self.assertIn(self.p["related"][0]["url"], section)

    def test_revision(self):
        old = deepcopy(self.report)
        self.p.update(version=2, title="New title")
        self.assertEqual(select(self.report, [old])["papers"], [])

    def test_normalized_title(self):
        old = deepcopy(self.report)
        self.p.update(paper_id="arxiv:9901.99998", title=self.p["title"].upper().replace("E", "Ｅ") + "!")
        self.assertFalse(select(self.report, [old])["papers"])

    def test_doi(self):
        self.p.update(doi="10.1234/ABC")
        old = deepcopy(self.report)
        self.p.update(paper_id="doi:10.1234/abc", doi="10.1234/abc", title="Journal version", version=None)
        self.assertFalse(select(self.report, [old])["papers"])

    def test_score(self):
        self.p["score"] += 1
        with self.assertRaises(ValueError):
            select(self.report)
        self.p["scores"]["relevance"] = 16
        with self.assertRaises(ValidationError):
            select(self.report)

    def test_window(self):
        self.p["published"] = "2020-01-01T00:00:00Z"
        with self.assertRaises(ValueError):
            select(self.report)

    def test_url(self):
        self.p["url"] = "javascript:alert(1)"
        with self.assertRaises(ValidationError):
            select(self.report)

    def test_unavailable(self):
        self.report["status"] = "unavailable"
        with self.assertRaises(ValueError):
            select(self.report)
        self.report["papers"] = []
        self.assertIn("検索不可", markdown(select(self.report)))

    def test_rank(self):
        other = deepcopy(self.p)
        other.update(title="Other", paper_id="arxiv:9901.12345", score=75)
        other["scores"]["impact"] += 1
        self.report.update(searched=2, papers=[self.p, other])
        self.assertEqual(select(self.report, limit=1)["papers"], [other])
