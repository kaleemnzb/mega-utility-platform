# Deputy Educational Officer (DyEO)

The dashboard lives at `education/dyeo/index.html` and reads one JSON file per day from `content/day-NN.json`. No study content has been added or converted from the supplied DOCX.

## Content file shape

Each future day file can use this structure:

```json
{
  "day": 1,
  "title": "Topic title",
  "summary": "Short introduction",
  "sections": {
    "master-notes": {
      "title": "Master Notes",
      "paragraphs": ["Approved note text."],
      "points": ["Key point"],
      "questions": []
    }
  }
}
```

Supported section IDs are `master-notes`, `pyqs`, `analytical-questions`, `mcq-practice`, `revision-points`, and `mock-test`. The dashboard renders text as text nodes rather than HTML.

The original Day 1 DOCX remains outside the public repository. `source/` is ignored by Git for local/private copies.
