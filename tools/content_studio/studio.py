"""Windows desktop entry point for local review and staging."""
import json
import os
import tkinter as tk
import webbrowser
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk
from tkinter.scrolledtext import ScrolledText

from enrichment import apply_reviews, export_questions, load_proposals, validate_proposal
from extract import RULES
from workspace import ROOT, Session, blocks


def open_file(path):
    if os.name == "nt":
        os.startfile(path)
    else:
        webbrowser.open(path.as_uri())


class WarningReview(simpledialog.Dialog):
    def __init__(self, parent, day, warnings):
        self.warnings = warnings
        super().__init__(parent, title=f"Day {day} • Review warnings")

    def body(self, frame):
        report = ScrolledText(frame, width=80, height=16, wrap="word")
        report.pack()
        report.insert("1.0", "\n\n".join(self.warnings))
        report.configure(state="disabled")
        self.confirmed = tk.BooleanVar(self)
        ttk.Checkbutton(frame, variable=self.confirmed,
                        text="I compared this day’s source and HTML and accept all listed warnings.").pack(pady=8)

    def validate(self):
        return self.confirmed.get()

    def apply(self):
        self.result = True


class AnswerReview(simpledialog.Dialog):
    def __init__(self, parent, bundle, ident, proposal):
        self.bundle, self.ident, self.proposal = bundle, ident, proposal
        super().__init__(parent, title=f"Day {bundle['day']} • Review {ident}")

    def body(self, frame):
        question = self.bundle["questions"][self.ident]
        notes = self.bundle["notes"]
        context = ScrolledText(frame, width=84, height=15, wrap="word")
        context.pack(fill="both", expand=True)
        for title, values in (("Question and options", question["context"]),
                              ("Supporting notes", {r: notes[r] for r in self.proposal["evidenceRefs"]})):
            context.insert("end", title + "\n")
            for ref, value in values.items():
                if isinstance(value, list):
                    value = "\n".join(" | ".join(row) for row in value)
                context.insert("end", f"{ref}   {value}\n\n")
        context.configure(state="disabled")
        self.fields = {}
        for key, title, height in (("answer", "Option ID" if question["options"] else "Answer", 2),
                                   ("explanation", "Explanation", 4)):
            ttk.Label(frame, text=title).pack(anchor="w")
            box = ScrolledText(frame, width=84, height=height, wrap="word")
            box.pack(fill="x")
            box.insert("1.0", self.proposal[key])
            self.fields[key] = box
        self.confirm = tk.BooleanVar(self)
        ttk.Checkbutton(frame, variable=self.confirm,
                        text="I verified that the cited notes support this answer and explanation.").pack(anchor="w")
        for box in self.fields.values():
            box.bind("<KeyRelease>", lambda event: self.confirm.set(False))

    def buttonbox(self):
        row = ttk.Frame(self)
        row.pack(pady=8)
        for label, command in (("Accept edited answer", self.ok), ("Reject", self.reject),
                               ("Leave unresolved", self.cancel)):
            ttk.Button(row, text=label, command=command).pack(side="left", padx=4)
        self.bind("<Escape>", self.cancel)

    def reject(self):
        self.result = False
        self.cancel()

    def validate(self):
        if not self.confirm.get():
            messagebox.showwarning("Evidence required", "Verify the cited notes or leave unresolved.", parent=self)
            return False
        edited = dict(self.proposal)
        edited.update({key: box.get("1.0", "end-1c").strip() for key, box in self.fields.items()})
        try:
            validate_proposal(self.bundle, self.ident, edited)
        except ValueError as exc:
            messagebox.showerror("Invalid proposal", str(exc), parent=self)
            return False
        self.result = edited
        return True


class Studio(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("GyanGem  •  Local Content Studio")
        self.geometry("1120x740")
        self.session = None
        self.paths, self.schedule, self.rules = [], None, None
        self.programmes = {}
        for path in sorted((ROOT / "education").glob("*/config.json")):
            config = json.loads(path.read_text(encoding="utf-8"))
            if config["contentModel"] == "day-based":
                self.programmes[config["displayName"]] = config
        self.status = tk.StringVar(value="Choose a programme and source files. All work stays private.")
        ttk.Label(self, text="GyanGem    /    Content Studio", font=("Segoe UI", 17, "bold")).pack(anchor="w", padx=16, pady=10)
        bar = self.row()
        self.programme = ttk.Combobox(bar, values=list(self.programmes), state="readonly", width=44)
        self.programme.pack(side="left")
        self.programme.current(0)
        self.programme.bind("<<ComboboxSelected>>", self.choose)
        ttk.Label(bar, text="   Study days  ").pack(side="left")
        self.count = ttk.Entry(bar, width=6)
        self.count.pack(side="left")
        self.count.bind("<KeyRelease>", self.invalidate)
        self.choose()
        self.button(bar, "Rules…", self.edit_rules)
        self.button(bar, "Clear schedule", lambda: self.set_schedule(None))
        bar = self.row()
        for label, function in [
            ("ZIP…", lambda: self.select([filedialog.askopenfilename(filetypes=[("ZIP", "*.zip")])])),
            ("Folder…", lambda: self.select([filedialog.askdirectory()])),
            ("Word files…", lambda: self.select(filedialog.askopenfilenames(filetypes=[("Word", "*.docx")]))),
            ("Schedule…", lambda: self.set_schedule(filedialog.askopenfilename(filetypes=[("Word", "*.docx")]))),
            ("Inventory…", self.scan), ("Process day", lambda: self.process(False)),
            ("Process all", lambda: self.process(True))]:
            self.button(bar, label, function)
        ttk.Label(self, textvariable=self.status, wraplength=980).pack(anchor="w", padx=16, pady=6)
        bar = self.row()
        for label, action in [("Inventory", self.inventory), ("Schedule", lambda: open_file(self.session.folder/"schedule.docx")),
                              ("Source", lambda: open_file(self.session.folder/f"day-{self.day()}.docx")),
                              ("Report", self.review), ("Extracted", self.extracted),
                              ("JSON", lambda: open_file(self.session.folder/f"draft-{self.day()}.json")),
                              ("Preview", lambda: open_file(self.session.preview(self.day()))),
                              ("Assign section", self.assign), ("Show/hide", self.visibility)]:
            self.button(bar, label, action)
        recovery = self.row()
        ttk.Label(recovery, text="Answer recovery").pack(side="left", padx=4)
        self.button(recovery, "Export questions", self.export_recovery)
        self.button(recovery, "Import and review…", self.import_recovery)
        bottom = self.row()
        bottom.pack_configure(side="bottom", pady=12)
        for label, action in [("Approve day", lambda: self.decide(False)), ("Reject day", self.reject),
                              ("Approve reviewed batch", lambda: self.decide(True)),
                              ("Stage approved days", self.stage), ("Private folder", lambda: open_file(self.session.folder))]:
            self.button(bottom, label, action)
        pane = ttk.Panedwindow(self, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=16, pady=6)
        self.tree = ttk.Treeview(pane, columns=("day", "state"), show="headings", selectmode="browse")
        for key, width in (("day", 65), ("state", 175)):
            self.tree.heading(key, text=key.title())
            self.tree.column(key, width=width)
        self.tree.bind("<<TreeviewSelect>>", self.review)
        listing = ttk.Scrollbar(self.tree, command=self.tree.yview)
        listing.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=listing.set)
        pane.add(self.tree)
        self.text = ScrolledText(pane, wrap="word", font=("Segoe UI", 11), padx=14, pady=10)
        pane.add(self.text, weight=1)
        self.show("1. Select a ZIP, folder or Word files. Add a schedule if needed.\n"
                  "2. Enter the study duration, then Inventory and choose a private folder.\n"
                  "3. Review the timetable and process days. Compare each source, report and preview.\n"
                  "4. Approve reviewed days and stage privately. Nothing here publishes to the site.")

    def row(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x", padx=14, pady=3)
        return bar

    def button(self, bar, label, action):
        def run():
            try:
                action()
            except (AttributeError, KeyError, IndexError) as exc:
                messagebox.showerror(label, f"Check inventory and process a selected day first. {exc}")
            except Exception as exc:
                messagebox.showerror(label, str(exc))
        ttk.Button(bar, text=label, command=run).pack(side="left", padx=2)

    def show(self, text):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.text.configure(state="disabled")

    def invalidate(self, event=None):
        if self.session:
            self.tree.delete(*self.tree.get_children())
            self.session = None
            self.show("Settings changed. Run Inventory to start a new review.")
        self.status.set(f"{len(self.paths)} source selection(s)   •   Schedule: {self.schedule or 'automatic'}")

    def choose(self, event=None):
        self.count.delete(0, "end")
        self.count.insert(0, self.programmes[self.programme.get()]["navigation"].get("dayCount", ""))
        self.invalidate()

    def select(self, paths):
        if paths and paths[0]:
            self.paths = paths
            self.schedule = None
            self.invalidate()

    def set_schedule(self, path):
        self.schedule = path
        self.invalidate()

    def edit_rules(self):
        file = filedialog.askopenfilename(title="Optional section regex rules", filetypes=[("JSON", "*.json")])
        if file:
            self.rules = json.loads(Path(file).read_text(encoding="utf-8"))
            self.invalidate()
        else:
            self.show(json.dumps(self.rules or RULES, indent=2))

    def scan(self):
        folder = filedialog.askdirectory(title="Select a private workspace outside the website")
        if not folder:
            return
        session = Session(self.programmes[self.programme.get()], int(self.count.get()), self.paths,
                          folder, self.schedule, self.rules)
        self.invalidate()
        self.session = session
        for n in sorted(session.files):
            self.tree.insert("", "end", iid=str(n), values=(n, "Ready"))
        self.inventory()

    def inventory(self):
        s = self.session
        self.status.set(str(s.folder))
        self.show("\n".join([*s.errors, *s.report, *[f"{n}   {items[0][0]}" for n, items in sorted(s.files.items())]]))

    def day(self):
        return int(self.tree.selection()[0])

    def process(self, batch):
        s = self.session
        days = sorted(s.files) if batch else [self.day()]
        if not days:
            self.inventory()
            return
        for i, n in enumerate(days, 1):
            self.status.set(f"Processing {i} of {len(days)}   •   Day {n}")
            self.tree.see(str(n))
            self.update_idletasks()
            try:
                s.process(n)
                errors, warnings = s.issues[n]
                state = "Blocked" if errors or s.errors else f"Review ({len(warnings)} flags)"
            except Exception as exc:
                state = "Failed"
                s.issues[n] = ([str(exc)], [])
            self.tree.set(str(n), "state", state)
        self.tree.selection_set(str(days[0]))
        self.status.set("Processing finished. Check the report and compare each preview to the original.")
        self.review()

    def review(self, event=None):
        if self.tree.selection() and self.session:
            n, s = self.day(), self.session
            errors, warnings = s.issues.get(n, ([], []))
            d = s.drafts.get(n, {})
            self.show("\n".join([s.files[n][0][0], d.get("title", ""), str(d.get("inventory", "")),
                *[f'{v["title"]}: {len(v["blockRefs"])} references' for v in d.get("tabs", {}).values()],
                *["BLOCKED   "+x for x in s.errors+errors], *["Review   "+x for x in warnings]]))

    def export_recovery(self):
        path = export_questions(self.session, self.day())
        messagebox.showinfo("Private recovery file", f"Fill only supported proposals in a copy of\n{path}")

    def import_recovery(self):
        n, s = self.day(), self.session
        path = filedialog.askopenfilename(initialdir=s.folder, filetypes=[("Recovery JSON", "*.json")])
        if not path:
            return
        bundle, pending = load_proposals(s, n, Path(path))
        decisions = {}
        for ident, proposal in pending.items():
            result = AnswerReview(self, bundle, ident, proposal).result
            if result is not None:
                decisions[ident] = result or None
        count = apply_reviews(s, n, bundle, decisions) if decisions else 0
        if count:
            self.tree.set(str(n), "state", "Review")
            self.review()
        self.status.set(f"Day {n} • {count} answers incorporated. {len(bundle['questions'])-count} unresolved.")

    def visibility(self):
        day = self.day()
        selection = simpledialog.askstring("Student visibility", "Toggle a flagged block or range, e.g. 12 or 12-15")
        if selection:
            first, _, last = selection.partition("-")
            self.session.toggle_visibility(day, int(first), int(last or first))
            self.tree.set(str(day), "state", "Review")
            self.extracted()

    def extracted(self):
        self.show("\n\n".join(("[Hidden] " if b.get("studentFacing") is False else
                    "[Review] " if "studentFacing" in b else "") + f'{b["sequence"]}   {b["id"]}   {b["type"]}   {b["tabs"]}\n' +
                   (b["text"] if "text" in b else "\n".join(" | ".join(r) for r in b["rows"]))
                   for b in blocks(self.session.drafts[self.day()])))

    def assign(self):
        n = self.day()
        value = simpledialog.askstring("Add references", "Enter first block, last block, section ID\n" +
                 ", ".join(self.session.drafts[n]["tabs"]) + "\nExample: 12 17 analytical-questions")
        if value:
            start, end, tab = value.split()
            verified = tab == "pyqs" and messagebox.askyesno("Provenance", "Verified against an official previous-year paper?")
            replace = messagebox.askyesno("Mapping", "Replace previous section assignments? Choose No to add a reference.")
            self.session.assign(n, int(start), int(end), tab, verified, replace)
            self.tree.set(str(n), "state", "Review")
            self.review()

    def reject(self):
        n = self.day()
        self.session.reject(n)
        self.tree.set(str(n), "state", "Rejected")

    def decide(self, batch):
        s = self.session
        days = [n for n in s.drafts if self.tree.set(str(n), "state").startswith("Review")] if batch else [self.day()]
        if not days or s.errors or any(s.issues[n][0] for n in days):
            raise ValueError("No eligible selection. Check the inventory and reports.")
        acknowledged = {}
        for n in days:
            try:
                s.review_digest(n)
            except ValueError:
                self.tree.set(str(n), "state", "Review")
                raise
            warnings = tuple(s.issues[n][1])
            if warnings and not WarningReview(self, n, warnings).result:
                return
            acknowledged[n] = warnings
        if messagebox.askyesno("Manual review", f"Approve days {days} after verifying sources, titles, "
                                "mappings, answers and previews?"):
            for n in days:
                s.approve(n, acknowledged=acknowledged[n])
                self.tree.set(str(n), "state", "Approved")

    def stage(self):
        approved = set(self.session.approvals)
        try:
            path = self.session.stage()
        finally:
            for n in approved.difference(self.session.approvals):
                self.tree.set(str(n), "state", "Review")
        self.show(f"Private proposal only. Nothing published.\n{path}\nInspect review-only.json before any release.")
        open_file(path)


if __name__ == "__main__":
    Studio().mainloop()
