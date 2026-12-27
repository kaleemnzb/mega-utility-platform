"""Inspect the next untranslated source range without exposing a live locale."""
import argparse
import json
from pathlib import Path

from preview import EDUCATION, HERE, git_blob_sha, load_preview, visible, PROGRAMMES

NAMES = {"dyeo":"dyeo", "telangana-history-geography":"telangana"}


def next_batch(programme, day, max_chars=8000, education=EDUCATION, manifest=None):
    path = education / programme / f"content/day-{day:02d}.json"
    raw = path.read_bytes()
    source = json.loads(raw)
    all_blocks = [b for p in source["parts"] for s in p["subsections"] for b in s["blocks"] if visible(b)]
    positions = {b["id"]: n for n,b in enumerate(all_blocks)}
    if len(positions) != len(all_blocks):
        raise ValueError("Duplicate source IDs")
    translated = set()
    exclusions = set()
    draft = HERE / "drafts" / f"{NAMES[programme]}-day-{day:02d}.json"
    if manifest is None and draft.exists():
        manifest = json.loads(draft.read_bytes())
    if manifest is not None and manifest.get("blocks"):
        versions, _ = load_preview(manifest, education)
        if manifest.get("publicationStatus") != "draft":
            raise ValueError("Draft inventory must not be publishable")
        translated = {b["id"] for b in versions["te"]}
        exclusions = set(manifest.get("excludedSourceBlocks", {}))
    pending = [b for b in all_blocks if b["id"] not in translated|exclusions]
    # Treat question groups as indivisible ranges, including their explanation
    # blocks. Oversized groups stay intact and are flagged for manual review.
    intervals = {}
    for b in all_blocks:
        refs = b.get("questionGroup", {}).get("sourceBlockRefs", [])
        group = [positions[r] for r in refs if r in positions]
        if group:
            group.append(positions[b["id"]])
            start,end = min(group),max(group)
            intervals[start] = max(end,intervals.get(start,start))
    spans=[]
    i=0
    while i<len(all_blocks):
        j=intervals.get(i,i)
        n=i
        while n<=j:
            j=max(j,intervals.get(n,n));n+=1
        spans.append(all_blocks[i:j+1])
        i=j+1
    result=[]
    chars=0
    pending_ids={b["id"] for b in pending}
    for span in spans:
        selected=[b for b in span if b["id"] in pending_ids]
        if not selected:continue
        # The preview validator disallows partial question-group selections;
        # never split a group even if it exceeds the requested target size.
        if len(selected)!=len(span):
            raise ValueError("A draft/exclusion cuts through a source question group; review grouping")
        size=sum(len(json.dumps(b.get("text",b.get("rows")),ensure_ascii=False)) for b in selected)
        if result and chars+size>max_chars:
            break
        result.extend(selected);chars+=size
    return {
        "programme": programme, "day": day, "sourceBlob": git_blob_sha(raw),
        "totalVisible":len(all_blocks), "translated":len(translated),
        "candidateExclusions":len(exclusions), "remaining":len(pending),
        "nextBatchBlocks":len(result), "nextBatchChars":chars,
        "batchExceedsTarget": chars>max_chars,
        "blocks":[{"id":b["id"],"type":b["type"],"role":b.get("readingRole"),
                   "source":b.get("text",b.get("rows"))} for b in result],
    }


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--programme",choices=PROGRAMMES,required=True)
    parser.add_argument("--day",type=int,required=True)
    parser.add_argument("--max-chars",type=int,default=8000)
    parser.add_argument("--out",type=Path,help="Optional private batch JSON outside the repository")
    args=parser.parse_args()
    if args.max_chars<1 or args.day<1:
        parser.error("Positive day and batch size required")
    packet=next_batch(args.programme,args.day,args.max_chars)
    if args.out:
        if EDUCATION.parent in args.out.resolve().parents:
            parser.error("Use a private batch output directory outside the checkout")
        args.out.parent.mkdir(parents=True,exist_ok=True)
        args.out.write_text(json.dumps(packet,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps({k:v for k,v in packet.items() if k!="blocks"},ensure_ascii=False))


if __name__=="__main__":
    main()
