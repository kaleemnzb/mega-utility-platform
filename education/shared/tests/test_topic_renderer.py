"""Synthetic fixtures only. No programme config or public page is written."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

SHARED = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SHARED / "python"))
from gyangem_education.topic_v1 import TopicLessonError, render_topic_lesson


def fixture(folder="computer-science"):
    config = json.loads((SHARED.parent / folder / "config.json").read_text(encoding="utf-8"))
    # Legacy callers supplied v1 navigation. No live programme uses it now.
    topics = dict(mode="topics", levelLabels=["Unit", "Lesson"])
    config.update(publicationStatus="active", contentModel="topic-based",
                  contentSchemaVersion="1.0", navigation=topics)
    if folder == "telangana-history-geography":
        config["navigation"] = dict(mode="tracks", tracks=[
            dict(id="telangana-" + key, displayName=key.title(), publicationStatus="planned",
                 baseUrl=config["baseUrl"] + key + "/", navigation=topics,
                 contentDirectory=config["contentDirectory"] + key + "/")
            for key in ("history", "movement", "geography")
        ])
    lesson = dict(schemaVersion="1.0", id="sample", programmeId=config["id"],
                  language=config["language"], title="Test <script>", order=1,
                  unit=dict(id="u", title="Unit", order=1),
                  chapter=dict(id="c", title="Chapter", order=1),
                  publicationStatus="published",
                  blocks=[dict(type="paragraph", id="p", order=1, text="हिंदी తెలుగు ∀ x ∈ ℕ & <img>")])
    return config, lesson


def question(**changes):
    block = dict(type="questionGroup", id="q", order=1, prompt="17. Test?",
                 classification="practice", questionType="mcq", answerMode="single",
                 options=[dict(id="b", text="Beta"), dict(id="a", text="Alpha")])
    return {**block, **changes}


class TopicTests(unittest.TestCase):
    def setUp(self):
        self.config, self.lesson = fixture()

    def render(self, *blocks):
        if blocks:
            self.lesson["blocks"] = list(blocks)
        return render_topic_lesson(self.config, self.lesson)

    def test_unicode_metadata_and_escaping(self):
        for folder in ("hindi-sahitya", "computer-science"):
            config, lesson = fixture(folder)
            lesson["description"] = 'A "quote"'
            page = render_topic_lesson(config, lesson)
            for part in (f'lang="{config["language"]}"', "हिंदी తెలుగు ∀ x ∈ ℕ &amp; &lt;img&gt;",
                         'rel="canonical"', config["baseUrl"] + "sample/", 'property="og:title"',
                         "A &quot;quote&quot;", 'data-lesson-id="sample"', "Unit", "Chapter"):
                self.assertIn(part, page)
            self.assertNotIn("<script>", page)
            self.assertNotIn('href="' + config["baseUrl"] + '"', page)

    def test_tracks(self):
        config, lesson = fixture("telangana-history-geography")
        lesson.update(language="te", topic=dict(id="t", title="Optional", order=1))
        for track in config["navigation"]["tracks"]:
            lesson["trackId"] = track["id"]
            with self.assertRaisesRegex(TopicLessonError, "not active"):
                render_topic_lesson(config, lesson, track_id=track["id"])
            track["publicationStatus"] = "active"
            page = render_topic_lesson(config, lesson, track_id=track["id"])
            for value in (track["baseUrl"] + "sample/", config["displayName"], track["displayName"],
                          "Optional", 'lang="te"'):
                self.assertIn(value, page)
        for selection in (None, "unknown", "telangana-history"):
            with self.assertRaises(TopicLessonError):
                render_topic_lesson(config, lesson, track_id=selection)

    def test_block_sequence_and_sources(self):
        self.lesson["source"] = dict(sourceType="source-document", documentId="doc", tableIndex=0)
        blocks = [dict(type="heading", level=2, text="Heading"),
                  dict(type="heading", level=3, text="Subheading"),
                  dict(type="paragraph", text="Body"), dict(type="definition", term="Term", text="Meaning"),
                  dict(type="example", text="Example text"),
                  dict(type="list", listStyle="ordered", items=["First", "Second"]),
                  dict(type="list", listStyle="unordered", items=["Item"]),
                  dict(type="table", headers=["Column"], rows=[["Cell"]], caption="Caption"),
                  dict(type="revisionNote", text="Revision"), dict(type="callout", tone="note", text="Note"),
                  dict(type="quote", text="Quotation", attribution="Credit")]
        page = self.render(*(dict(b, id=f"b{i}", order=i) for i, b in enumerate(blocks, 1)))
        cursor = 0
        for marker in ("Table:</b> 0", "<h2", "<h3", "Body", "<dt>", "Example text", "<ol", "First",
                       "Second", "<ul", "<table", "Caption", "Column", "Cell", "Revision", "Note", "Credit"):
            cursor = page.index(marker, cursor) + len(marker)

    def test_practice_without_solution(self):
        page = self.render(question())
        for value in ("Practice question", "17. Test?", "option-q:b"):
            self.assertIn(value, page)
        self.assertLess(page.index("Beta"), page.index("Alpha"))
        for value in ("Answer:", "Explanation:", "Official"):
            self.assertNotIn(value, page)

    def test_answers_and_pyq(self):
        page = self.render(question(classification="pyq", sourceExam=dict(name="Exam", year=2020),
                                    source=dict(sourceType="official-pyq", documentId="exam-ref"),
                                    answer="a", explanation="Reason"),
                           question(id="q2", order=2, answerMode="multiple", answer=["b", "a"]),
                           dict(type="questionGroup", id="q3", order=3, questionType="short-answer",
                                classification="practice", prompt="Prompt", answer=["Free text"]))
        for value in ("Official Previous Year Question", "Exam (2020)", "exam-ref", "Reason",
                      "Answer:</strong> a: Alpha", "b: Beta; a: Alpha", "Free text"):
            self.assertIn(value, page)

    def test_invalid_questions(self):
        for q in (question(answer="missing"), question(classification="pyq"),
                  question(answerMode="multiple", answer=["a"]),
                  question(options=[dict(id="a", text="A")] * 2)):
            with self.assertRaises(TopicLessonError):
                self.render(q)

    def test_blank_content_after_heading(self):
        heading = dict(type="heading", id="h", order=1, level=2, text="Title")
        # Unicode NEXT LINE survives JavaScript trim() in the shared validator.
        for block in (dict(type="paragraph", text="\u0085"),
                      dict(type="list", listStyle="unordered", items=["\u0085"]),
                      question(prompt="\u0085")):
            with self.subTest(kind=block["type"]), self.assertRaisesRegex(TopicLessonError, "substantive"):
                self.render(heading, dict(block, id="b", order=2))

    def test_publication(self):
        for status in ("draft", "review", "ready", "archived"):
            with self.assertRaises(TopicLessonError):
                render_topic_lesson(self.config, dict(self.lesson, publicationStatus=status))
        for changes in (dict(trackId="extra"), dict(programmeId="wrong"), dict(blocks=[]),
                        dict(blocks=[dict(type="heading", id="h", order=1, level=2, text="Title")]),
                        dict(blocks=[dict(type="table", id="x", order=1, headers=[""], rows=[[""]])]),
                        dict(title="  "), dict(chapter=None), dict(blocks=[question(type="script")]),
                        dict(blocks=[question(), question(order=2)]),
                        dict(blocks=[question(), question(id="other")])):
            with self.assertRaises(TopicLessonError):
                render_topic_lesson(self.config, {**self.lesson, **changes})

    def test_invalid_programme_and_root(self):
        for changes in (dict(publicationStatus="planned"), dict(navigation={}),
                        dict(baseUrl="https://www.gyangem.com/education/../")):
            with self.assertRaises(TopicLessonError):
                render_topic_lesson({**self.config, **changes}, self.lesson)
        with self.assertRaises(TopicLessonError):
            render_topic_lesson(self.config, self.lesson, root_url="https://example.org")

    def test_cli_preserves_output(self):
        with tempfile.TemporaryDirectory() as folder:
            config, lesson, out = [Path(folder) / name for name in ("config.json", "lesson.json", "out.html")]
            config.write_text(json.dumps(self.config), encoding="utf-8")
            command = [sys.executable, SHARED / "python/render_topic_lesson.py",
                       "--config", config, "--lesson", lesson, "--out", out]
            lesson.write_text(json.dumps(self.lesson, ensure_ascii=False), encoding="utf-8")
            result = subprocess.run(command, capture_output=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            original = out.read_bytes()
            self.assertEqual(original, self.render().encode())
            for invalid in ("{", json.dumps(dict(self.lesson, blocks=[question(answer="bad")]))):
                lesson.write_text(invalid, encoding="utf-8")
                result = subprocess.run(command, capture_output=True)
                self.assertNotEqual(result.returncode, 0)
                self.assertIn(b"not generated", result.stderr)
                self.assertEqual(out.read_bytes(), original)
