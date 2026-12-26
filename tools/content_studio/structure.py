"""Conservative private review of numbered study parts and conversational lines.

No educational block is deleted or rewritten. Programme structure can be
configured independently of the seven shared rendering tabs.
"""
import re
from collections import defaultdict

# The default DyEO profile is deliberately independent of the renderer and is
# overridable under extensions.studyStructure, including disabling it.
DYEO = {
    "requiredParts": [1, 2, 3, 4, 5], "optionalParts": [6],
    "partTabs": {"1": "master-notes", "2": "master-notes", "3": "master-notes",
                 "4": "mcq-practice", "5": "mock-test", "6": "revision-points"},
    "partTitles": {
        "1": r"foundation(?:al)?(?: revision)? (?:notes|learning)|foundation notes",
        "2": r"detailed|conceptual (?:understanding|revision)",
        "3": r"exam(?:ination)? intelligence",
        "4": r"practice set|previous.year.style|pyq.style|comprehensive quick.revision",
        "5": r"master test|final (?:master |exam.oriented )?revision|final consolidation|final exam.oriented",
        "6": r"revision|consolidation|scholar audit|advanced exam",
    },
}
PART = re.compile(r"(?i)^(?:day\s*(\d+)\b.{0,130}?)?\(?\s*part\s*(\d{1,2})\b"
                  r"\s*(?:of\s*\d+\b\s*)?(?:[:：–—\-→.)]\s*|$)(.*)$")
DAY_TITLE = re.compile(r"(?i)^day\s*(\d+)\s*[:：–—-]\s*(\S.*)$")
COMPLETE = re.compile(r"(?i)^(?:(?:day\s*\d+\s*[,–—-]\s*)?part\s*\d+|day\s*\d+)"
                      r"\s+(?:is\s+)?complet(?:e|ed)(?: successfully)?[.!]?(?:\s*(?:type|proceed|go|day\s*\d+\s+(?:is\s+)?complet(?:e|ed))\b.{0,140})?$")
ACK = re.compile(r"(?i)^(?:go|next|yes|continue|proceed|ok|okay|sure)[.!]?$" )
WORKED = re.compile(r"(?i)^worked for \d+\s*(?:s|seconds?|m|min(?:utes?)?)$")
PROCEED = re.compile(r"(?i)^(?:type\s+)?[\"'‘’“”]?proceed to part\s*\d+[\"'‘’“”]?(?:\s+to continue)?[.!]?$" )
REFERENCE = re.compile(r"(?i)\b(?:prompt|schedule)\d*\.(?:txt|docx)\b")
PART_COMMAND = re.compile(r"(?i)^(?:part|day)\s*\d+[.!]?$")
TOP_REQUEST = re.compile(r"(?i)^give top \d+ concepts from this day as (?:a )?super revision review in table format[.!]?$")
CORRECTION = re.compile(r"(?i)^there is no part \d+[.!]?$")
CONVERSATION = re.compile(r"(?i)^(?:you(?:'re| are) (?:right|absolutely right)|i(?:'m| am) sorry|"
                          r"good catch|understood[.!]|as per your (?:project|master prompt|frozen)|"
                          r"(?:i|we) will (?:follow|continue|not (?:invent|create))|do we have part|give top \d+ concepts|"
                          r"(?:according to|using) your (?:frozen|approved|saved|master)|as per your saved|"
                          r"i incorrectly wrote)\b")


def profile(config):
    value = config.get("extensions", {}).get("studyStructure", DYEO if config.get("id") == "dyeo" else None)
    return value if isinstance(value, dict) and value.get("requiredParts") else None


def text_of(block):
    return block.get("text", "").strip()


def workflow_flags(blocks):
    """Only whole-line, non-educational transitions are hidden automatically.

    Long explanations and unconfirmed workflow prose remain review suggestions.
    Standalone acknowledgments are contextual, not global word filters.
    """
    previous = ""
    result = {}
    for i, block in enumerate(blocks):
        text = text_of(block)
        if block["type"] not in {"paragraph", "heading", "listItem"}:
            if block["type"] != "sourceSpacing":
                previous = ""
            continue
        if not text:
            continue
        if COMPLETE.fullmatch(text) or PROCEED.fullmatch(text):
            result[i] = (True, "confirmed study-session transition")
        elif ACK.fullmatch(text) and (COMPLETE.fullmatch(previous) or PROCEED.fullmatch(previous)):
            result[i] = (True, "acknowledgment following a study-session transition")
        elif PART_COMMAND.fullmatch(text) and (COMPLETE.fullmatch(previous) or PROCEED.fullmatch(previous)):
            # A bare part number may be the real split heading. Hide only
            # when the next nonempty item repeats that part as a full heading.
            following = next((text_of(b) for b in blocks[i+1:i+5] if text_of(b)), "")
            number = re.search(r"\d+", text)[0]
            match = PART.match(following)
            if text.lower().startswith("part") and match and match[2] == number and match[3].strip():
                result[i] = (True, "numbered command before repeated full part heading")
        elif TOP_REQUEST.fullmatch(text) or (CORRECTION.fullmatch(text) and COMPLETE.fullmatch(previous)):
            result[i] = (True, "confirmed conversational request or correction")
        elif WORKED.fullmatch(text) or REFERENCE.fullmatch(text):
            result[i] = (True, "confirmed interface or workflow file label")
        elif REFERENCE.search(text) or CONVERSATION.search(text):
            result[i] = (False, "possible workflow or conversation text; retain educational details")
        previous = text
    return result


def numbered_parts(blocks, config, day, warnings, audit, other_day=()):
    """Return verified heading candidates; report missing/short/repeated parts.

    Heading-like outlines near one another are ignored. A bare numbered header
    is supported when the next nonempty paragraph has its configured role.
    Review counts are heuristic, never a factual syllabus audit.
    """
    p = profile(config)
    if not p:
        return {}
    titles = p.get("partTitles", {})
    tabs = p.get("partTabs", {})
    expected = set(p["requiredParts"]) | set(p.get("optionalParts", []))
    texts = [(i, text_of(b)) for i,b in enumerate(blocks) if b["type"] != "table" and text_of(b)]
    candidates = []
    for k,(i,text) in enumerate(texts):
        if len(text) > 190 or i in other_day or blocks[i].get("studentFacing") is False:
            continue
        m = PART.match(text)
        if not m or (m[1] and int(m[1]) != day) or int(m[2]) not in expected:
            continue
        n = int(m[2]); label = m[3].strip(" ()")
        pattern = titles.get(str(n), "")
        if not pattern:
            continue
        # Reject internal completion/audit subheadings, but permit a named final
        # revision section. A split heading is not a bare dialogue prompt.
        if re.search(r"(?i)^(?:coverage|completion|quick revision table)|\b(?:foundation|practice set) (?:audit|completion audit|coverage check)\b", label):
            continue
        next_text = texts[k+1][1] if k+1 < len(texts) else ""
        if re.match(r"(?i)^(?:as per your|as requested|as discussed).{0,110}\b(?:should contain|will contain|will cover)\b", next_text):
            continue
        if label and re.search(pattern, label, re.I) or not label and not PART.match(next_text) and re.search(pattern, next_text, re.I) and len(next_text)<140:
            candidates.append((k, i, n))
    # A run of several *different* part labels without study material is an
    # outline or checklist, not a run of empty chapters.
    outlines = set()
    run = []
    # Include numbered labels even if they lack the configured role phrase;
    # a completion summary often uses abbreviated, heterogeneous labels.
    raw_labels = []
    for k,(i,t) in enumerate(texts):
        m = PART.match(t) if len(t)<190 else None
        if m and (not m[1] or int(m[1])==day):
            raw_labels.append((k,i,int(m[2])))
    for candidate in raw_labels + [(10**9, -1, -1)]:
        if run and candidate[0] != run[-1][0] + 1:
            if len({x[2] for x in run}) >= 3:
                outlines.update(x[1] for x in run)
            run = []
        run.append(candidate)
    if outlines:
        audit["outlineHeadings"] = [blocks[i]["id"] for i in sorted(outlines)]
        warnings.add("Consecutive part labels may be a summary outline or empty sections; verify source")
    candidates = [(i,n) for _,i,n in candidates if i not in outlines]
    result, by_part = {}, defaultdict(list)
    for j,(i,n) in enumerate(candidates):
        stop = candidates[j+1][0] if j+1<len(candidates) else len(blocks)
        # End at the first completion message for this part, if present.
        completion = re.compile(rf"(?i)^part\s*{n}\s+(?:is\s+)?complete\b")
        stop = next((k for k in range(i+1,stop) if completion.match(text_of(blocks[k]))),stop)
        body = [b for k,b in enumerate(blocks[i+1:stop],i+1) if k not in other_day
                and b.get("studentFacing", True) and b["type"] != "sourceSpacing"]
        words = sum(len((text_of(b) or " ".join(c for r in b.get("rows",[]) for c in r)).split()) for b in body)
        record = dict(part=n, heading=blocks[i]["id"], words=words, blocks=len(body))
        by_part[n].append(record)
        if words < 20:
            warnings.add(f'{blocks[i]["id"]}: Part {n} may be empty or unusually short; verify original')
        result[i] = (str(n), [tabs.get(str(n), "master-notes")])
    audit["parts"] = [rec for n in sorted(by_part) for rec in by_part[n]]
    for n in p["requiredParts"]:
        if n not in by_part:
            warnings.add(f"Part {n}: heading not recognized; verify whether content is present")
    for n,records in by_part.items():
        if sum(r["words"]>=20 for r in records)>1:
            warnings.add(f"Part {n}: multiple substantive sections; compare and preserve unique material")
    return result


def other_day_flags(blocks, day, warnings, audit):
    """Identify a foreign-day section only at a strong section boundary.

    A short day heading must be followed by a numbered part heading, or itself
    contain one. Mere study references to another day never start exclusion.
    """
    foreign = None
    result = {}
    nonempty = [(i,text_of(b)) for i,b in enumerate(blocks) if text_of(b)]
    transitions = {}
    for k,(i,text) in enumerate(nonempty):
        m = DAY_TITLE.fullmatch(text)
        if not m or len(text)>160:
            continue
        n = int(m[1])
        if n == day:
            transitions[i] = None
        elif PART.match(text) or any(PART.match(t) for _,t in nonempty[k+1:k+4]):
            transitions[i] = n
    for i,b in enumerate(blocks):
        if i in transitions:
            foreign = transitions[i]
        if foreign is not None and b["type"] != "sourceSpacing":
            result[i] = (False, f"possible content for Day {foreign}; compare with that day's source")
    if result:
        audit["otherDayBlocks"] = [blocks[i]["id"] for i in result]
        warnings.add("Possible other-day section detected; inspect the flagged source range before approval")
    return result
