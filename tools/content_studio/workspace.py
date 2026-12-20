"""Private review session. Production configuration and public files are read-only."""
import hashlib
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from tempfile import mkdtemp
from urllib.parse import urlsplit

from extract import extract, inventory, read_schedule

ROOT = Path(__file__).resolve().parents[2]
SHARED = ROOT / "education/shared"
sys.path.insert(0, str(SHARED / "python"))
from gyangem_education.day_v2 import render_day, validate_configured_day
from render_dashboard import render_dashboard


def encode(obj):
    return (json.dumps(obj, ensure_ascii=False, indent=2) + "\n").encode()


def write(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encode(obj))


def check_config(config):
    result = subprocess.run(["node", SHARED / "tests/validate-studio-config.mjs"],
                            input=encode(config), capture_output=True)
    if result.returncode:
        raise ValueError(result.stderr.decode(errors="replace"))
    if config["contentModel"] != "day-based":
        raise ValueError("Select a day-based programme")


def blocks(data):
    return [b for p in data["parts"] for sub in p["subsections"] for b in sub["blocks"]]


def validate_refs(data):
    items = blocks(data)
    ids = {b["id"] for b in items}
    if len(ids) != len(items) or len(items) != data["inventory"]["extractedBlocks"]:
        raise ValueError("Missing or duplicate blocks")
    for b in items:
        if b["type"] != "sourceSpacing" and not b["tabs"]:
            raise ValueError("Unmapped block " + b["id"])
        if not set(b["tabs"]) <= data["tabs"].keys():
            raise ValueError("Unknown study section")
        if not set(b.get("questionGroup", {}).get("sourceBlockRefs", [])) <= ids:
            raise ValueError("Missing question reference")
    for key, tab in data["tabs"].items():
        if tab["blockRefs"] != [b["id"] for b in items if key in b["tabs"]]:
            raise ValueError("Incorrect source mapping for " + key)


class Session:
    def __init__(self, config, count, paths, private, schedule=None, rules=None):
        private = Path(private).resolve()
        if private.is_relative_to(ROOT):
            raise ValueError("Choose a private folder outside the repository")
        if count < 1:
            raise ValueError("Enter the approved number of study days")
        self.config = deepcopy(config)
        self.config["navigation"]["dayCount"] = count
        check_config(self.config)
        if len({tab["id"] for tab in config["navigation"]["studyTabs"]}) != len(config["navigation"]["studyTabs"]):
            raise ValueError("Duplicate study section IDs")
        self.rules = rules
        self.folder = Path(mkdtemp(prefix="GyanGem-", dir=private))
        self.files, schedules, other = inventory(paths, schedule)
        self.report = ["Unrecognized file: " + name for name in other]
        self.titles, self.errors = {}, []
        self.drafts, self.issues, self.approvals = {}, {}, {}
        self.rejected = set()
        self.acknowledged = {}
        if len(schedules) > 1:
            self.errors.append("Select one schedule explicitly")
        elif schedules:
            raw = schedules[0][1]
            (self.folder / "schedule.docx").write_bytes(raw)
            self.titles, self.errors = read_schedule(raw, count)
        self.report.extend(f"Day {n}: {title}" for n, title in self.titles.items())
        missing = sorted(set(range(1, count+1)) - self.files.keys())
        if missing:
            self.report.append(f"Days absent from this selection: {missing}")
        for n, files in self.files.items():
            if len(files) > 1 or not 1 <= n <= count:
                self.errors.append(f"Duplicate or out-of-range day {n}: {[f[0] for f in files]}")
        if not self.files:
            self.errors.append("No daily DOCX files found")
        write(self.folder / "inventory.json", dict(report=self.report, errors=self.errors,
              files={n: [f[0] for f in files] for n, files in self.files.items()}))

    def process(self, day):
        self.invalidate(day)
        if len(self.files[day]) != 1:
            raise ValueError("Resolve duplicate documents first")
        self.rejected.discard(day)
        self.drafts.pop(day, None)
        raw = self.files[day][0][1]
        (self.folder / f"day-{day}.docx").write_bytes(raw)
        excluded, controls, structure = [], [], {}
        data, errors, warnings = extract(raw, day, self.config, self.titles.get(day, ""), self.rules,
                                         excluded_images=excluded, excluded_controls=controls, structure_audit=structure)
        self.drafts[day] = data
        self.issues[day] = errors, warnings
        unmapped = [b["id"] for b in blocks(data) if not b["tabs"] and b["type"] != "sourceSpacing"]
        review = {key: [dict(id=b["id"], group=b["reviewGroup"], reason=b["reviewReason"], source=b["source"])
                        for b in blocks(data) if "reviewGroup" in b and b["studentFacing"] == visible]
                  for key, visible in (("recommendedHide", False), ("uncertain", True))}
        write(self.folder / f"report-{day}.json", dict(inventory=data["inventory"], errors=errors, cleaning=review,
              structure=structure, cleaningLevels=dict(educational=sum("reviewGroup" not in b for b in blocks(data) if b["type"] != "sourceSpacing"),
                  uncertain=len(review["uncertain"]), recommendedHide=len(review["recommendedHide"])),
              excludedControlCount=len(controls), excludedControls=controls,
              warnings=warnings, excludedImages=excluded, unmapped=unmapped,
              sourceHash=hashlib.sha256(raw).hexdigest()))
        self.save(day)
        validate_refs(data)

    def invalidate(self, day):
        self.approvals.pop(day, None)
        self.acknowledged.pop(day, None)
        self.record()

    def save(self, day):
        self.invalidate(day)
        write(self.folder / f"draft-{day}.json", self.drafts[day])

    def record(self):
        write(self.folder / "decisions.json", dict(
            approved=self.approvals, rejected=sorted(self.rejected),
            acknowledgedWarnings=self.acknowledged))

    def reject(self, day):
        self.rejected.add(day)
        self.save(day)

    def assign(self, day, start, end, tab, verified=False, replace=False):
        data = self.drafts[day]
        if tab not in data["tabs"] or tab == "pyqs" and not verified:
            raise ValueError("Unknown section or unverified PYQ")
        items = blocks(data)
        if not 1 <= start <= end <= len(items):
            raise ValueError("Invalid block range")
        for b in items[start-1:end]:
            if replace:
                b["tabs"] = []
            if tab not in b["tabs"]:
                b["tabs"].append(tab)
        for key, section in data["tabs"].items():
            section["blockRefs"] = [b["id"] for b in items if key in b["tabs"]]
        self.rejected.discard(day)
        self.save(day)

    def toggle_visibility(self, day, number, end=None):
        data = self.drafts[day]
        items = blocks(data)
        end = number if end is None else end
        if not 1 <= number <= end <= len(items):
            raise ValueError("Choose a block or range from Extracted")
        selected = items[number-1:end]
        if any("studentFacing" not in b for b in selected):
            raise ValueError("Only flagged blocks can change visibility")
        if len({b["studentFacing"] for b in selected}) != 1:
            raise ValueError("Select blocks with the same visibility")
        for item in selected:
            item["studentFacing"] = not item["studentFacing"]
        data["inventory"]["excludedInterfaceBlocks"] = sum(b.get("studentFacing") is False for b in items)
        self.save(day)

    def other_day_blocks(self, day):
        return [b for b in blocks(self.drafts[day])
                if b.get("reviewReason", "").startswith("possible content for Day ")]

    def set_other_day_visibility(self, day, *, visible, confirmed):
        if not confirmed:
            raise ValueError("Review the flagged other-day content before changing visibility")
        data = self.drafts[day]
        selected = self.other_day_blocks(day)
        for b in selected:
            b["studentFacing"] = bool(visible)
        data["inventory"]["excludedInterfaceBlocks"] = sum(b.get("studentFacing") is False for b in blocks(data))
        self.save(day)
        return len(selected)

    def copy_for_render(self, day):
        data = deepcopy(self.drafts[day])
        validate_refs(data)
        # Hidden source text stays in the private draft, never in staged JSON.
        hidden = {b["id"] for b in blocks(data) if b.get("studentFacing") is False}
        if hidden:
            for part in data["parts"]:
                for sub in part["subsections"]:
                    sub["blocks"] = [b for b in sub["blocks"] if b["id"] not in hidden]
            data["parts"] = [p for p in data["parts"] if any(b["type"] != "sourceSpacing" for sub in p["subsections"] for b in sub["blocks"])]
            data["partOrder"] = [p["id"] for p in data["parts"]]
            for section in data["tabs"].values():
                section["blockRefs"] = [ref for ref in section["blockRefs"] if ref not in hidden]
            for b in blocks(data):
                if "questionGroup" in b:
                    group = b["questionGroup"]
                    group["sourceBlockRefs"] = [ref for ref in group["sourceBlockRefs"] if ref not in hidden]
            data["inventory"]["extractedBlocks"] = len(blocks(data))
            data["inventory"]["mappedBlocks"] = sum(bool(b["tabs"]) for b in blocks(data))
            data["inventory"]["spacingBlocks"] = sum(b["type"] == "sourceSpacing" for b in blocks(data))
            validate_refs(data)
        for item in blocks(data):
            for key in ("formatting", "reviewGroup", "reviewReason"):
                item.pop(key, None)
        data["source"]["contentStatus"] = "source-complete"
        config = deepcopy(self.config)
        config["publicationStatus"] = "active"
        config["navigation"]["publishedDays"] = [day]
        validate_configured_day(data, config)
        return data, config

    def preview(self, day):
        data, config = self.copy_for_render(day)
        path = self.folder / f"preview-{day}.html"
        path.write_text(render_day(data, config), encoding="utf-8")
        return path

    def review_digest(self, day):
        errors, warnings = self.issues[day]
        foreign = [b for b in self.other_day_blocks(day) if b.get("studentFacing", True)]
        problems = self.errors + errors + (["Review and hide the other-day section or correct the source before approval"] if foreign else [])
        if problems:
            self.invalidate(day)
            raise ValueError("\n".join(problems))
        raw = encode(self.drafts[day])
        digest = hashlib.sha256(raw).hexdigest()
        try:
            matches = (self.folder / f"draft-{day}.json").read_bytes() == raw
        except OSError:
            matches = False
        if not matches or (day in self.approvals and (
                self.approvals[day] != digest or self.acknowledged.get(day) != tuple(warnings))):
            self.invalidate(day)
            raise ValueError(f"Day {day} changed or is missing. Reprocess and review before approval.")
        return digest

    def approve(self, day, *, acknowledged=()):
        digest = self.review_digest(day)
        if tuple(acknowledged) != tuple(self.issues[day][1]):
            raise ValueError(f"Acknowledge all current warnings for day {day}")
        self.copy_for_render(day)
        self.rejected.discard(day)
        self.approvals[day] = digest
        self.acknowledged[day] = tuple(acknowledged)
        self.record()

    def stage(self):
        for day in list(self.approvals):
            self.review_digest(day)
        if not self.approvals or self.errors or self.rejected.intersection(self.approvals):
            raise ValueError("Resolve inventory errors and approve at least one day")
        config = deepcopy(self.config)
        config["publicationStatus"] = "active"
        nav = config["navigation"]
        previous = set(nav["publishedDays"])
        nav["publishedDays"] = sorted(previous.union(self.approvals))
        check_config(config)
        content = Path(config["contentDirectory"])
        target = Path(urlsplit(config["baseUrl"]).path.strip("/"))
        if target.is_absolute() or ".." in target.parts:
            raise ValueError("Invalid programme path")
        prepared = {}
        for day in nav["publishedDays"]:
            if day in self.approvals:
                data, _ = self.copy_for_render(day)
                raw = encode(data)
            else:
                raw = (ROOT / content / f"day-{day:02d}.json").read_bytes()
                data = json.loads(raw)
            prepared[day] = (raw, render_day(data, config))
        temp = Path(mkdtemp(prefix="building-", dir=self.folder))
        (temp / content).mkdir(parents=True)
        write(temp / target / "config.json", config)
        urls = []
        for day, (raw, html) in prepared.items():
            (temp / content / f"day-{day:02d}.json").write_bytes(raw)
            route = nav["dayRoutePattern"].format(day=day)
            (temp / target / route).mkdir(parents=True)
            (temp / target / route / "index.html").write_bytes(html.encode())
            urls.append(config["baseUrl"].rstrip("/") + "/" + route)
        (temp / target / "index.html").write_bytes(render_dashboard(config, temp).encode())
        write(temp / "review-only.json", dict(proposedSitemap=[config["baseUrl"], *urls],
              proposedNavigation=nav, approved=sorted(self.approvals),
              replacing=sorted(previous.intersection(self.approvals))))
        return temp.rename(temp.with_name("staging-" + temp.name[9:]))
