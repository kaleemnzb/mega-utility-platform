"""Compile conservative, block-local reading hints for both v2.0 views."""
import re

BULLET = re.compile(r"^[•▪◦‣*–-]\s+")
NUMBERED = re.compile(r"^(\d+)[.)]\s+")


def emphasis(block, limit):
    """Only short, partial runs at verified source offsets qualify."""
    text = block.get("text", "")
    spans = []
    for run in block.get("formatting", []):
        start = run.get("offset")
        if start is None or not text.startswith(run["text"], start):
            continue
        value = run["text"].strip()
        start += len(run["text"]) - len(run["text"].lstrip())
        if not value or not any(c.isalnum() for c in value):
            continue
        kind = "mark" if run["highlight"] else "strong"
        end = start + len(value)
        if spans and spans[-1][2] == kind and not text[spans[-1][1]:start].strip():
            spans[-1][1] = end
        else:
            spans.append([start, end, kind])
    # Word often splits one fully styled sentence into many separate runs.
    excessive = {kind for kind in ("strong", "mark")
                 if sum(end-start for start, end, tag in spans if tag == kind) > len(text.strip()) * .60}
    return [span for span in spans if span[2] not in excessive and span[1]-span[0] <= limit and
            not re.search(r"[.!?。！？।\n]", text[span[0]:span[1]])]


def configured_emphasis(block, policy, limit):
    """Optional, single short source span when Word provided no usable emphasis."""
    text = block.get("text", "")
    if (not limit or block["type"] != "paragraph" or block.get("readingRole")
            or "studentFacing" in block or "metadata" in block["source"]):
        return []
    patterns = []
    if policy.get("emphasizeDates") and not re.search(r"[=±×÷]", text):
        patterns.append(r"(?<![\w.])(?:1[0-9]{3}|20[0-9]{2})(?!\w|\.\d)")
    if policy.get("emphasizeDefinitions"):
        patterns.append(r"^[^:：.!?।\n]{2,32}(?=[:：]\s+\S)")
    for term in policy.get("keyTerms", []):
        if term.strip():
            patterns.append(r"(?<!\w)" + re.escape(term.strip()) + r"(?!\w)")
    for pattern in patterns:
        match = re.search(pattern, text, re.I)
        if (match and len(match[0]) <= min(limit, len(text.strip()) * .35)
                and not re.search(r"[.!?।\n]", match[0])):
            return [[match.start(), match.end(), "strong"]]
    return []


def list_runs(items, policy):
    """Preserve literal markers and infer only parallel runs of short phrases."""
    infer = policy.get("inferShortLists", True)
    cues = ("syllabus coverage", "characteristics", "advantages", "disadvantages", "functions",
            "examples", "features", "विशेषताएँ", "विशेषताएं", "लाभ", "हानियाँ", "उदाहरण",
            "कार्य", "లక్షణాలు", "ఉదాహరణలు", *policy.get("listIntroductions", []))
    i = 0
    while i < len(items):
        first = items[i]
        text = first.get("text", "").strip()
        lead = items[i-1].get("text", "").strip() if i else ""
        named = any(lead.rstrip(":：").casefold().endswith(c.casefold()) for c in cues if c.strip())
        intro = named or lead.endswith((":", "：")) and not items[i-1].get("readingRole")
        numbered = NUMBERED.match(text)
        literal = bool(numbered or BULLET.match(text))
        steps = numbered and intro and re.search(r"(?i)\b(?:steps|instructions|procedure)\b", lead)
        if not literal and not (intro and infer):
            i += 1
            continue
        j = i
        while j < len(items):
            b = items[j]
            value = b.get("text", "").strip()
            candidate = steps and b.get("inferredHeading") and "level" not in b
            if (not candidate and (b["type"] != "paragraph" or b.get("readingRole"))
                    or "studentFacing" in b
                    or b["tabs"] != first["tabs"] or not value or value.endswith(("?", ":", "："))):
                break
            if numbered:
                number = NUMBERED.match(value)
                if not number or int(number[1]) != int(numbered[1])+j-i:
                    break
            elif literal:
                if not BULLET.match(value):
                    break
            elif (len(value.split()) > (10 if named else 7) or len(value) > (90 if named else 58) or re.search(r"[.!?।]\s+|[:：\t]", value)
                  or value.endswith((".", "।")) != text.endswith((".", "।"))
                  or re.match(r"(?i)^(this|these|those|it|they|he|she|we|therefore|however)\b", value)
                  or re.search(r"(?i)\b(?:is|was|were|has|have|are|occurred|became|means|explains|shows|"
                               r"because|therefore|resulted|includes|describes)\b|(?:है|हैं|था|थी|थे)[।.]?$", value)
                  or NUMBERED.match(value) or BULLET.match(value)):
                break
            j += 1
        # A colon plus short, parallel fragments is evidence even for an
        # unfamiliar lead-in. Long or sentence-like runs need stronger cues.
        compact = sum(len(b["text"].split()) <= 4 for b in items[i:j])
        evidence = literal or named or lead.casefold().startswith("remember ") or compact >= max(2, (j-i+1)//2)
        if (evidence and j-i >= (2 if literal else 3)
                and (not numbered or intro or "revision-points" in first["tabs"])):
            for index in range(i, j):
                item = items[index]
                item.pop("readingRole", None)
                item["type"] = "listItem"
                item["list"] = dict(listId=first["id"], format="decimal" if numbered else "bullet",
                                    literal=literal, ordinal=int(numbered[1])+index-i if numbered else 1)
        i = max(j, i+1)


def normalize(parts, config):
    policy = config.get("extensions", {}).get("reading", {})
    limit = policy.get("maxEmphasisCharacters", 48)
    for part in parts:
        for sub in part["subsections"]:
            items = sub["blocks"]
            by_id = {b["id"]: b for b in items}
            for b in items:
                if "questionGroup" not in b:
                    continue
                answered = False
                for ref in b["questionGroup"]["sourceBlockRefs"]:
                    child = by_id[ref]
                    text = child.get("text", "").strip()
                    if child is b:
                        role = "prompt"
                    elif re.match(r"(?i)^(?:(?:correct|model)\s+)?(?:ans(?:wer)?|उत्तर)\s*[:：.–-]", text):
                        role, answered = "answer", True
                    elif not answered and re.match(r"(?i)^\(?[a-h][.):]", text):
                        role = "option"
                    else:
                        role = "explanation"
                    child["readingRole"] = role
            previous = sub.get("title") or part["title"]
            for b in items:
                text = b.get("text", "").strip()
                if b["type"] == "sourceSpacing":
                    continue
                if b["type"] == "heading":
                    if text == previous.strip():
                        b["readingRole"] = "repeat"
                    elif b.get("level", 1) > 1 or re.match(r"^(?:\d+\.\d+|[A-Za-z][.)]\s)", text):
                        b["readingRole"] = "subheading"
                    else:
                        b["readingRole"] = "heading"
                previous = text if b["type"] == "heading" else ""
                if b.get("readingRole") not in {"option", "explanation", "answer"}:
                    spans = emphasis(b, limit) or configured_emphasis(b, policy, limit)
                    if spans:
                        b["emphasis"] = spans
            list_runs(items, policy)
            for b in items:
                b.pop("inferredHeading", None)
    return {"reading": True}
