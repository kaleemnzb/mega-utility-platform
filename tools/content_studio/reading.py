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


def list_runs(items, infer):
    """Keep literal markers in the source text, including their original numbering."""
    i = 0
    while i < len(items):
        first = items[i]
        text = first.get("text", "").strip()
        lead = items[i-1].get("text", "").strip() if i else ""
        intro = lead.endswith((":", "：")) and not items[i-1].get("readingRole")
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
            elif (len(value.split()) > 7 or len(value) > 58 or re.search(r"[.!?।]\s+|[:：\t]", value)
                  or value.endswith((".", "।")) != text.endswith((".", "।"))
                  or re.match(r"(?i)^(this|these|those|it|they|he|she|we|therefore|however)\b", value)
                  or NUMBERED.match(value) or BULLET.match(value)):
                break
            j += 1
        evidence = literal or re.search(
            r"(?i)\b(include[sd]?|following|examples?|sources|evidence|examine|reveal|recorded|"
            r"understand|categories|reconstruct|factors|considered|against|remember|writings|traditionally)\b", lead)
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
                    spans = emphasis(b, limit)
                    if spans:
                        b["emphasis"] = spans
            list_runs(items, policy.get("inferShortLists", True))
            for b in items:
                b.pop("inferredHeading", None)
    return {"reading": True}
