#!/usr/bin/env python3
"""Extract a numbered, column-layout standard into paragraph-keyed JSON.

The pipeline is tuned for the EAC/TeST family of standards (two text columns,
clause numbers in a side gutter, body text at 10pt, headings at 15pt and 20pt),
but every document-specific value is an argument, so a new PDF needs no code
change.

Usage:
    mutool draw -F stext -o all.xml "Standard.pdf"
    python3 extract.py --xml all.xml --out work --pages 6-44 \
        --header "Tree,Planting,Standard" --zones zones.json --md work/draft.md

Outputs, in --out:
    items.json      one record per clause: number, page, column, y, title, text
    footnotes.json  page footnotes: number, page, text
    draft.md        optional first-cut Markdown (no tables, no figure notes)

zones.json maps a page number to boxes that hold a table, so their cells do not
become phantom clauses:
    {"16": [[0, 600, 105, 300], [0, 600, 500, 700]]}

zones.json is a JSON object: page -> list of [x0, x1, y0, y1] in PDF points,
origin top-left, as printed by mutool.
"""

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET

# Layout constants. A4 width is 595pt; the left column starts at 64/98pt, the
# right column at 313/346pt, so 300 separates them cleanly.
COL_SPLIT = 300.0     # x0 below this is the left column
GUTTER_LEFT = 70.0    # clause numbers sit left of this in the left column
GUTTER_RIGHT = 325.0  # and left of this in the right column
FRAME_GAP = 16.0      # vertical gap (pt) that starts a new text frame
HEADING_SIZE = 14     # font size at or above this is a heading
TITLE_SIZE = 13       # same-baseline title line
FOOT_MIN_Y = 650.0    # page footnotes live below this
FOOT_X = (108.0, 132.0)

NUM = re.compile(r"^\d+(?:\.\d+)*$")
HEADNUM = re.compile(r"^(\d+(?:\.\d+)*)\.?\s+(\S.*)$")
CAPTION = re.compile(r"^(PICTURE|FIGURE|Figure|TABLE|Table)\s*\d+[a-z]?\s*[:.\u2013-]")
DONE = re.compile(r"[.!?\u201d\u2019)\]]$")
SUP = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")


def runs(line):
    return [("".join(c.get("c") or "" for c in f.findall("char")), f.get("name") or "",
             round(float(f.get("size") or 0))) for f in line.findall("font")]


def page_lines(page):
    """Lines of one page, minus caption blocks (reported separately)."""
    out = []
    for block in page.findall("block"):
        if any(CAPTION.match("".join(c.get("c") for c in ln.iter("char")).strip())
               for ln in block.findall("line")):
            continue
        for ln in block.findall("line"):
            box = [float(v) for v in ln.get("bbox").split()]
            rr = runs(ln)
            text = "".join(t for t, _, _ in rr)
            if not text.strip():
                continue
            best = max(rr, key=lambda r: len(r[0].strip()))
            out.append(dict(x0=box[0], y0=box[1], text=text, runs=rr, size=best[2]))
    return out


def decorate(line):
    """Bold and italic runs become Markdown, except inside headings."""
    out = []
    for text, name, size in line["runs"]:
        if size >= HEADING_SIZE or not text.strip():
            out.append(text)
            continue
        core = text.strip()
        lead = text[: len(text) - len(text.lstrip())]
        trail = text[len(text.rstrip()):]
        if "Bold" in name:
            out.append(f"{lead}**{core}**{trail}")
        elif "Itali" in name:
            out.append(f"{lead}*{core}*{trail}")
        else:
            out.append(text)
    return "".join(out)


def join(prev, nxt, force=False):
    """Glue a wrapped line onto the text so far."""
    if not prev:
        return nxt
    p, n = prev.rstrip(), nxt.lstrip()
    if re.match(r"^[-\u2013]\s", n):   # a real bullet ("-" or an en dash)
        return p + "\n- " + n[1:].lstrip()
    if re.match(r"^-\S", n):          # this layout breaks *before* the hyphen
        return p + n
    if p.endswith("-") and not p.endswith("--") and not force:
        head = p[:-1]
        last = head.split()[-1] if head.split() else ""
        if re.match(r"^[a-zà-ÿ(]", n) or len(last) <= 3:
            return head + n
    return p + " " + n


def text_of(lines):
    text, force = "", False
    for line in sorted(lines, key=lambda l: (l["y0"], l["x0"])):
        piece = decorate(line)
        if piece.strip() in ("-", "\u2013"):
            text = text + "\n- " if text else "- "
            force = True
            continue
        if not text and re.match(r"^\u2013\s", piece.lstrip()):
            text = "- " + piece.lstrip()[1:].lstrip()   # a list may open the paragraph
            continue
        text = join(text, piece, force)
        force = False
    return text


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--xml", required=True, help="mutool -F stext output")
    ap.add_argument("--out", default=".", help="directory for items.json, footnotes.json")
    ap.add_argument("--pages", default=None, help="body page range, e.g. 6-44")
    ap.add_argument("--header", default="", help="running-header words, comma separated")
    ap.add_argument("--zones", default=None, help="JSON file: page -> table boxes")
    ap.add_argument("--md", default=None, help="also write a first-cut Markdown draft here")
    args = ap.parse_args()

    root = ET.parse(args.xml).getroot()
    pages = root.findall("page")
    first, last = (1, len(pages))
    if args.pages:
        a, _, b = args.pages.partition("-")
        first, last = int(a), int(b or a)
    header = {w.strip() for w in args.header.split(",") if w.strip()}
    zones = {}
    if args.zones:
        with open(args.zones) as fh:
            zones = {int(k): v for k, v in json.load(fh).items()}

    def is_page_number(line):
        return bool(NUM.match(line["text"].strip())) and 280 < line["x0"] < 320 and line["y0"] > 790

    def is_running_header(line):
        return line["x0"] > 480 and line["y0"] < 110 and line["text"].strip() in header

    def in_zone(page_number, line):
        return any(z0 <= line["x0"] < z1 and y0 <= line["y0"] < y1
                   for z0, z1, y0, y1 in zones.get(page_number, []))

    # ---- collect lines and footnotes -------------------------------------
    lines, footnotes, foot_start = [], [], {}
    for page_number, page in enumerate(pages, 1):
        if not first <= page_number <= last:
            continue
        page_text = page_lines(page)
        candidates = [l for l in page_text
                      if l["y0"] > FOOT_MIN_Y and FOOT_X[0] <= l["x0"] <= FOOT_X[1]
                      and re.match(r"^\d{1,2}\s+\S", l["text"].strip()) and l["size"] <= 10
                      and not is_page_number(l) and not in_zone(page_number, l)]
        if candidates:
            foot_start[page_number] = min(l["y0"] for l in candidates)
        for line in page_text:
            if is_page_number(line) or is_running_header(line) or in_zone(page_number, line):
                continue
            if page_number in foot_start and line["y0"] >= foot_start[page_number] - 0.5:
                footnotes.append(dict(page=page_number, y=line["y0"], x=line["x0"],
                                      text=line["text"].strip()))
                continue
            line["page"] = page_number
            line["col"] = 0 if line["x0"] < COL_SPLIT else 1
            line["txt"] = line["text"].strip()
            lines.append(line)

    # ---- frames: each column cut where the vertical gap grows ------------
    frames = []
    for key in sorted({(l["page"], l["col"]) for l in lines}):
        column = sorted([l for l in lines if (l["page"], l["col"]) == key],
                        key=lambda l: (l["y0"], l["x0"]))
        current = [column[0]]
        for prev, nxt in zip(column, column[1:]):
            if nxt["y0"] - prev["y0"] > FRAME_GAP:
                frames.append(current)
                current = []
            current.append(nxt)
        frames.append(current)

    # ---- clause labels: gutter numbers, plus inline "5.6.12 Text" --------
    labels = []
    for frame in frames:
        for line in frame:
            gutter = GUTTER_LEFT if line["col"] == 0 else GUTTER_RIGHT
            if line["x0"] >= gutter:
                continue
            text = line["txt"]
            m = re.match(r"^(\d+(?:\.\d+)+)\.$", text)   # a number printed as "3.9.6."
            if m:
                text = m.group(1)
            if NUM.match(text):
                labels.append(dict(num=text, page=line["page"], col=line["col"], y=line["y0"],
                                   line=line, title=None, frame=frame))
            elif line["size"] >= HEADING_SIZE:
                m = HEADNUM.match(text)
                if m:
                    labels.append(dict(num=m.group(1), page=line["page"], col=line["col"],
                                       y=line["y0"], line=line, title=m.group(2).strip(),
                                       frame=frame))
            else:
                m = re.match(r"^(\d+(?:\.\d+)+)\s+(\S.*)$", text)
                if m:
                    labels.append(dict(num=m.group(1), page=line["page"], col=line["col"],
                                       y=line["y0"], line=line, title=None, frame=frame,
                                       prefix=m.group(2)))

    def sort_key(n):
        return tuple(int(x) for x in n.split("."))

    labels.sort(key=lambda d: (sort_key(d["num"]), d["page"], d["y"], d["col"]))
    column_lines = {}
    for line in lines:
        column_lines.setdefault((line["page"], line["col"]), []).append(line)
    label_ids = {id(d["line"]) for d in labels}

    # ---- titles: same baseline, then wrapped continuation lines ----------
    def looks_like_title(line):
        if line["size"] >= TITLE_SIZE:
            return True
        rr = [(t, n) for t, n, _ in line["runs"] if t.strip()]
        if rr and all("Bold" in n for _, n in rr):
            # 10pt bold subtitles ("Compression belts") but not bold lead-ins
            # ("Main advantages:"), which are body text.
            return len(line["txt"].split()) <= 4 and not line["txt"].rstrip().endswith(":")
        return False

    for d in labels:
        same = sorted([x for x in d["frame"]
                       if abs(x["y0"] - d["y"]) < 3.2 and x["x0"] > d["line"]["x0"] + 8],
                      key=lambda x: x["x0"])
        if not d["title"] and same and id(same[0]) not in label_ids and looks_like_title(same[0]):
            d["title"] = same[0]["txt"]
            label_ids.add(id(same[0]))
        if not d["title"]:
            continue
        start = d["y"]
        follow = sorted([x for x in column_lines[(d["page"], d["col"])]
                         if start + 3 < x["y0"] < start + 60 and id(x) not in label_ids],
                        key=lambda x: x["y0"])
        for line in follow:
            if (line["size"] >= HEADING_SIZE and line["x0"] >= d["line"]["x0"] - 2
                    and not (line["x0"] > 480 and line["y0"] < 120)):
                d["title"] += " " + line["txt"]
                label_ids.add(id(line))
                d["y"] = line["y0"]
            else:
                break

    # ---- paragraph start: a number can sit below its own first line ------
    for d in labels:
        terminal = [x["y0"] for x in d["frame"]
                    if id(x) not in label_ids and x["y0"] < d["y"] - 1
                    and x["y0"] > d["y"] - 45 and DONE.search(x["txt"].strip())]
        d["eff"] = (max(terminal) + 1.0) if terminal else d["y"] - 0.5

    for d in labels:
        siblings = sorted([x for x in labels if x["frame"] is d["frame"]], key=lambda x: x["y"])
        index = siblings.index(d)
        nxt = siblings[index + 1] if index + 1 < len(siblings) else None
        end = nxt["eff"] if nxt else None
        d["body"] = [x for x in d["frame"]
                     if id(x) not in label_ids and x is not d["line"]
                     and x["y0"] > d["eff"] and (end is None or x["y0"] < end)]
        d["text"] = text_of(d["body"])
        if d.get("prefix"):
            d["text"] = join(d["prefix"], d["text"])

    items = [dict(num=d["num"], page=d["page"], col=d["col"], y=d["y"], title=d["title"],
                  text=d["text"], frame=d["frame"]) for d in labels]
    for item in items:
        item.pop("prefix", None)

    # ---- lines above a frame's first label belong to the previous clause -
    first_label = {}
    for d in labels:
        key = id(d["frame"])
        if key not in first_label or d["y"] < first_label[key]["y"]:
            first_label[key] = d
    for d in labels:
        if d is not first_label[id(d["frame"])]:
            continue
        lead = [x for x in d["frame"] if id(x) not in label_ids and x["y0"] < d["eff"] - 0.1]
        if not lead:
            continue
        index = [i for i, it in enumerate(items) if it["num"] == d["num"]][0]
        if index:
            items[index - 1]["text"] = join(items[index - 1]["text"], text_of(lead))

    # ---- frames with no label continue a paragraph in progress -----------
    by_frame = {}
    for d in labels:
        by_frame.setdefault(id(d["frame"]), []).append(d)
    for frame in frames:
        if id(frame) in by_frame:
            continue
        body = [x for x in frame if id(x) not in label_ids]
        if not body:
            continue
        page_number = frame[0]["page"]
        same = [l for l in items if l["page"] == page_number and l["text"].strip()]
        if not same:
            same = [l for l in items if l["page"] < page_number]
        if not same:
            continue
        open_ = [l for l in same if not DONE.search(l["text"].strip())]
        pool = open_ or same
        col = body[0]["col"]
        y_min = min(x["y0"] for x in body)
        column_labels = [d for d in labels if d["page"] == page_number and d["col"] == col]
        above_column = bool(column_labels) and y_min < min(d["y"] for d in column_labels) - 1
        previous_page = [l for l in items if l["page"] == page_number - 1
                         and l["text"].strip() and not DONE.search(l["text"].strip())]
        first_y = min((l["y"] for l in same), default=10 ** 9)
        if y_min < first_y + 5 and previous_page:
            target = max(previous_page, key=lambda l: sort_key(l["num"]))
        elif col == 1 and above_column:
            candidates = [l for l in pool if l["col"] == 0 and l["y"] <= y_min + 60]
            target = (max(candidates, key=lambda l: l["y"]) if candidates
                      else max(pool, key=lambda l: sort_key(l["num"])))
        else:
            target = max(pool, key=lambda l: sort_key(l["num"]))
        target["text"] = join(target["text"], text_of(body))

    for item in items:
        item.pop("frame", None)

    # ---- footnotes: number, page, text -----------------------------------
    notes = []
    for note in sorted(footnotes, key=lambda f: (f["page"], f["y"])):
        m = re.match(r"^(\d{1,2})\s+(.*)$", note["text"])
        if m:
            notes.append(dict(page=note["page"], num=int(m.group(1)), text=m.group(2)))
        elif notes:
            notes[-1]["text"] = join(notes[-1]["text"], note["text"])

    with open(f"{args.out}/items.json", "w") as fh:
        json.dump(items, fh, ensure_ascii=False, indent=0)
    with open(f"{args.out}/footnotes.json", "w") as fh:
        json.dump(notes, fh, ensure_ascii=False, indent=0)

    if args.md:
        write_draft(items, notes, args.md)

    numbers = [it["num"] for it in items]
    breaks = [(a, b) for a, b in zip(numbers, numbers[1:]) if sort_key(b) < sort_key(a)]
    print(f"items {len(items)}  footnotes {len(notes)}  frames {len(frames)}")
    print(f"max depth {max(n.count('.') + 1 for n in numbers)}  order breaks {len(breaks)}")
    if breaks:
        print("  first break:", breaks[0], file=sys.stderr)


def write_draft(items, notes, path):
    """Headings by dot depth, paragraphs after them; tables and figure notes
    are inserted afterwards by hand."""
    def clean(text):
        text = text.replace("\u00a0", " ").replace("****", "")
        text = text.replace("\u201e", "\u201c")
        text = re.sub(r"(\w)\u201c", lambda m: m.group(1) + "\u201d", text)
        text = re.sub(r"(?<=[A-Za-z])/ (?=[A-Za-z])", "/", text)
        text = re.sub(r"\s+([,.;:])", r"\1", text)
        return re.sub(r"[ ]{2,}", " ", text).strip()

    def fmt(text):
        text = clean(text)
        text = re.sub(r"\*\*(\d{1,2})\*\*", lambda m: m.group(1).translate(SUP), text)
        text = re.sub(r"\s*•\s*", "\n- ", text)
        if "\n- " not in text:
            return text
        head, rest = text.split("\n- ", 1)
        head = head.strip()
        parts = [p.strip() for p in rest.split("\n- ")]
        lead = head + ("\n\n" if head.endswith((":", ".")) else ":\n\n")
        return lead + "\n".join("- " + p for p in parts)

    # notes follow the clause that cites them, falling back to the last of the page
    placed = {}
    for note in notes:
        marker = str(note["num"]).translate(SUP)
        hits = [it for it in items if marker in it["text"] or f"**{note['num']}**" in it["text"]]
        if hits:
            target = hits[0]["num"]
        else:
            on_page = [it for it in items if it["page"] == note["page"]]
            target = max(on_page, key=lambda it: tuple(int(x) for x in it["num"].split(".")))["num"]
        placed.setdefault(target, []).append(f"_{marker} {fmt(note['text'])}_")

    blocks = []
    for item in items:
        level = min(item["num"].count(".") + 1, 4)
        shown = item["num"] + "." if level == 1 and not item["num"].endswith(".") else item["num"]
        title = re.sub(r"\s+", " ", item["title"]).strip() if item["title"] else ""
        block = f"{'#' * level} {shown}" + (f" {title}" if title else "")
        body = fmt(item["text"])
        if body:
            block += "\n\n" + body
        blocks.append(block)
        for note in placed.get(item["num"], []):
            blocks.append(note)

    with open(path, "w") as fh:
        fh.write("\n\n".join(blocks) + "\n")


if __name__ == "__main__":
    main()
