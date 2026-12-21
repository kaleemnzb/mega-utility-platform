"""Private, offline answer recovery. Imported text is never an approval."""
import hashlib
import json
from copy import deepcopy
from uuid import uuid4
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile
from zlib import error as ZlibError

from extract import MCQ_OPTION, VERDICT
from workspace import blocks, encode, validate_refs, write


def packet(session, day):
    digest = session.review_digest(day)
    raw = session.files[day][0][1]
    source_hash = hashlib.sha256(raw).hexdigest()
    report = json.loads((session.folder / f"report-{day}.json").read_bytes())
    if report["sourceHash"] != source_hash or (session.folder / f"day-{day}.docx").read_bytes() != raw:
        raise ValueError("Source mismatch. Reprocess the original document.")
    data = session.drafts[day]
    validate_refs(data)
    index = {b["id"]: b for b in blocks(data)}
    grouped = {ref for b in index.values() for ref in b.get("questionGroup", {}).get("sourceBlockRefs", [])}
    notes, questions, proposals = {}, {}, {}
    for ident, b in index.items():
        if b.get("studentFacing") is False:
            continue
        group = b.get("questionGroup")
        if not group:
            if (ident not in grouped and "metadata" not in b["source"] and "reviewGroup" not in b
                    and b["type"] in {"paragraph", "listItem", "table"}):
                value = b.get("text") or b.get("rows", [])
                if value and (isinstance(value, str) or any(c.strip() for row in value for c in row)):
                    notes[ident] = value
            continue
        status = group["answerStatus"]
        if status not in {"missing", "explanation-only", "self-assessment", "conflicting"}:
            continue
        refs = group["sourceBlockRefs"]
        options, context, choices = {}, {}, set()
        ambiguous = status == "conflicting"
        for ref in refs:
            child = index[ref]
            if child.get("studentFacing") is False:
                ambiguous = True
                continue
            context[ref] = child.get("text") or child.get("rows", [])
            if child.get("readingRole") == "option":
                lines = [f'{child["optionLabel"]}. {child["text"]}'] if child.get("optionLabel") else child["text"].splitlines()
                for line in lines:
                    match = MCQ_OPTION.match(line)
                    if not match or not line[match.end():].strip() or match[1].upper() in options:
                        ambiguous = True
                        continue
                    choices.add(line[match.end():].strip().casefold())
                    options[match[1].upper()] = dict(block=ref, text=line)
        mcq = group["questionType"] == "mcq"
        if mcq and (len(options) < 2 or len(choices) != len(options)
                    or sorted(options) != list("ABCDEFGH"[:len(options)])):
            ambiguous = True
        questions[ident] = dict(status=status, context=context, options=options, reviewOnly=ambiguous)
        if not ambiguous:
            binding = hashlib.sha256(encode([digest, ident, questions[ident]])).hexdigest()
            proposals[ident] = dict(questionHash=binding, answer="", explanation="", evidenceRefs=[])
    return dict(format="gyangem-recovery-1", programme=data["programmeId"], day=day,
                sourceHash=source_hash, draftHash=digest, notes=notes, questions=questions, proposals=proposals)


def export_questions(session, day):
    bundle = packet(session, day)
    path = session.folder / f"recovery-{day}-{uuid4().hex[:8]}.json"
    write(path, bundle)
    return path


def unique_keys(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate JSON key in recovery file")
    return result


def validate_proposal(bundle, ident, proposal):
    if ident not in bundle["proposals"] or not isinstance(proposal, dict) or set(proposal) != {
            "questionHash", "answer", "explanation", "evidenceRefs"}:
        raise ValueError(f"{ident}: unknown, ambiguous or invalid proposal")
    if proposal["questionHash"] != bundle["proposals"][ident]["questionHash"]:
        raise ValueError(f"{ident}: proposal belongs to another question or draft")
    for field in ("answer", "explanation"):
        if not isinstance(proposal[field], str) or not proposal[field].strip():
            raise ValueError(f"{ident}: missing {field}")
    options = bundle["questions"][ident]["options"]
    if options and proposal["answer"] not in options:
        raise ValueError(f"{ident}: choose one exact option ID")
    if options:
        for text in bundle["questions"][ident]["context"].values():
            for line in text.splitlines() if isinstance(text, str) else []:
                verdict = VERDICT.match(line)
                if verdict and verdict[1].upper() == proposal["answer"] and verdict[2].lower() == "incorrect":
                    raise ValueError(f"{ident}: source explicitly marks this option incorrect")
    refs = proposal["evidenceRefs"]
    if (not isinstance(refs, list) or not refs or any(not isinstance(r, str) or r not in bundle["notes"]
                                                    for r in refs) or len(set(refs)) != len(refs)):
        raise ValueError(f"{ident}: cite distinct same-day note IDs")


def load_proposals(session, day, path):
    incoming = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    return validate_incoming(session, day, incoming)


def validate_incoming(session, day, incoming):
    expected = packet(session, day)
    if not isinstance(incoming, dict):
        raise ValueError("Expected a recovery JSON object")
    proposals = incoming.pop("proposals", None)
    if not isinstance(proposals, dict) or incoming != {k: v for k, v in expected.items() if k != "proposals"}:
        raise ValueError("Stale or altered source, draft, question, option or note. Export again.")
    pending = {}
    for ident, proposal in proposals.items():
        if ident in expected["proposals"] and proposal == expected["proposals"][ident]:
            continue
        validate_proposal(expected, ident, proposal)
        pending[ident] = proposal
    return expected, pending


def export_batch(session):
    """Keep each day's existing recovery format, including its own integrity checks."""
    path = session.folder / f"recovery-days-{uuid4().hex[:8]}.zip"
    failures = {}
    if not session.drafts:
        raise ValueError("Process at least one day first")
    with ZipFile(path, "x", ZIP_DEFLATED) as archive:
        for day in sorted(session.drafts):
            try:
                bundle = packet(session, day)
            except (ValueError, OSError, KeyError) as exc:
                failures[day] = str(exc)
                continue
            archive.writestr(f"recovery-day-{day:02d}.json", encode(bundle))
    return path, failures


def load_batch(session, paths):
    """Read JSON in memory. Never extract archive paths or choose between duplicate days."""
    batches, failures, seen = {}, [], set()

    def collect(name, read):
        try:
            incoming = json.loads(read().decode("utf-8-sig"), object_pairs_hook=unique_keys)
            day = incoming.get("day") if isinstance(incoming, dict) else None
            if type(day) is not int or day not in session.drafts:
                raise ValueError("Unknown or unprocessed day")
            if day in seen:
                batches.pop(day, None)
                raise ValueError(f"Multiple recovery files for day {day}. Day skipped.")
            seen.add(day)
            batches[day] = validate_incoming(session, day, incoming)
        except (ValueError, KeyError, OSError, BadZipFile, RuntimeError, ZlibError) as exc:
            failures.append(f"{name} — {exc}")

    for path in paths:
        if path.suffix.lower() != ".zip":
            collect(path.name, path.read_bytes)
            continue
        try:
            with ZipFile(path) as archive:
                for member in archive.infolist():
                    if member.is_dir() or not member.filename.lower().endswith(".json"):
                        continue
                    if member.file_size > 32 * 1024 * 1024:
                        failures.append(f"{member.filename} exceeds 32 MiB")
                        continue
                    collect(f"{path.name}/{member.filename}", lambda: archive.read(member))
        except (OSError, BadZipFile) as exc:
            failures.append(f"{path.name} — {exc}")
    return batches, failures


def apply_batch(session, batches, decisions, *, confirmed=False):
    """Only explicit selections may change a draft. Each day is checked again."""
    if not confirmed and any(p is not None for rows in decisions.values() for p in rows.values()):
        raise ValueError("Confirm the supporting evidence for all selected answers")
    counts, failures = {}, []
    for day, rows in decisions.items():
        if not rows:
            continue
        try:
            bundle, pending = batches[day]
            if not rows.keys() <= pending.keys():
                raise ValueError("Selection includes a question outside this import")
            for ident, proposal in rows.items():
                if proposal is not None and proposal.get("evidenceRefs") != pending[ident]["evidenceRefs"]:
                    raise ValueError("Citations changed. Import and review again.")
            counts[day] = apply_reviews(session, day, bundle, rows)
        except (ValueError, KeyError, OSError) as exc:
            failures.append(f"Day {day} — {exc}")
    return counts, failures


def apply_reviews(session, day, bundle, decisions):
    """Recheck the snapshot after the modal review. None means rejected."""
    current = packet(session, day)
    if bundle != current:
        raise ValueError("The day changed during review. Export again.")
    data = deepcopy(session.drafts[day])
    index = {b["id"]: b for b in blocks(data)}
    accepted = set()
    for ident, proposal in decisions.items():
        if ident not in current["proposals"]:
            raise ValueError("Unknown or unresolved question")
        if proposal is None:
            continue
        validate_proposal(current, ident, proposal)
        first = index[ident]
        group = first["questionGroup"]
        refs = group["sourceBlockRefs"]
        section = next(sub["blocks"] for part in data["parts"] for sub in part["subsections"]
                       if first in sub["blocks"])
        pos = section.index(index[refs[-1]]) + 1
        for offset, role in enumerate(("answer", "explanation")):
            ref = f"{ident}-reviewed-{role}"
            section.insert(pos + offset, dict(id=ref, type="paragraph", text=proposal[role].strip(),
                           tabs=list(first["tabs"]), readingRole=role,
                           source=dict(kind="reviewed", evidenceRefs=proposal["evidenceRefs"])))
            refs.append(ref)
        group["answerStatus"] = "reviewed"
        accepted.add(ident)
    items = blocks(data)
    for number, item in enumerate(items, 1):
        item["sequence"] = number
    for key, tab in data["tabs"].items():
        tab["blockRefs"] = [b["id"] for b in items if key in b["tabs"]]
    data["inventory"]["extractedBlocks"] = len(items)
    data["inventory"]["mappedBlocks"] = sum(bool(b["tabs"]) for b in items)
    validate_refs(data)
    write(session.folder / f"recovery-review-{day}-{uuid4().hex}.json",
          dict(day=day, sourceHash=current["sourceHash"], draftHash=current["draftHash"], decisions=decisions))
    if accepted:
        errors, warnings = session.issues[day]
        remaining = [w for w in warnings if not any(w.startswith((f"{q}: no answer identified",
                     f"{q}: explanation without explicit answer", f"{q}: self-assessment without answer"))
                     for q in accepted)]
        remaining.extend(f"{q}: verify reviewed answer and evidence in preview" for q in sorted(accepted))
        session.issues[day] = errors, remaining
        session.drafts[day] = data
        session.save(day)
    return len(accepted)
