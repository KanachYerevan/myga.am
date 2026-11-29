---
name: PDF to Markdown
description: Transcribe a numbered technical standard from PDF into Markdown keyed to its own clause numbers, with tables rebuilt, figures as page-referenced notes and footnotes kept.
summary: "Method and extractor for turning a column-layout PDF standard into one Markdown file numbered by the document's own clauses."
---

# PDF to Markdown

The standards in `static/documents/` are typeset in two columns with clause numbers in a side gutter, so their text layer reads out of order. Converting one is a reconstruction, not a text dump: the numbering decides paragraph order, and everything that is not prose (tables, figures, footnotes) has to be rebuilt or noted.

## Output

- One `.md` beside its PDF, named after it. Front matter carries `title`, `source` (the PDF filename) and `summary`.
- Numbered body only: skip cover, editorial, table of contents, appendices, references and abbreviations.
- Heading level is the dot depth of the number, capped at four: `# 5.`, `## 5.2`, `### 5.2.1`, `#### 5.2.1.3`. The section level keeps its trailing dot, deeper levels do not.
- Section titles come from the body, not from the TOC; the two sometimes disagree.

## 1. Get the text layer

```sh
mutool draw -F stext -o /tmp/opencode/work/all.xml "static/documents/Standard.pdf"
```

`mutool info` gives the page count. Scratch work belongs in `/tmp/opencode`: the file tools refuse paths outside the workspace, so read scratch back through the shell.

Dump each page's first lines to find the body range, and dump whole pages wherever a table appears.

## 2. Run the extractor

`scripts/extract.py` is the pipeline that produced the pruning, planting and cabling conversions. It takes the XML and a handful of arguments; nothing document-specific is hardcoded.

```sh
python3 .agents/skills/pdf-to-md/scripts/extract.py \
  --xml /tmp/opencode/work/all.xml --out /tmp/opencode/work \
  --pages 6-44 --header "Tree,Planting,Standard" \
  --zones /tmp/opencode/work/zones.json --md /tmp/opencode/work/draft.md
```

- `--pages` is the numbered body only.
- `--header` lists the running-header words printed top right; they would otherwise land inside paragraphs.
- `--zones` maps a page to `[x0, x1, y0, y1]` boxes holding a table, so its cells do not become phantom clauses. Build the file by eye from a page dump.
- It writes `items.json` (number, page, column, y, title, text), `footnotes.json`, and with `--md` a first-cut draft.

Read the printed `items`, `footnotes`, `max depth` and `order breaks`. Order breaks must be zero; if they are not, a number was misread and everything after it is suspect.

## 3. Reading order

Three facts decide the layout, and all three have bitten before:

- Clause numbers sit in the gutter at x≈64 (left column) and x≈313 (right), body text at x≈98 and x≈346. Columns split at x≈300.
- A page can stack two bands of two columns. Sorting lines by y then gives the wrong order, so order paragraphs by their printed numbers and drop frames into that sequence.
- A paragraph crosses column and page breaks. A frame with no clause number continues the paragraph still open at that break: if it starts at the top of a page, the last unfinished paragraph on the previous page; if it sits above the first number of the right column, the last unfinished paragraph in that page's left column; otherwise the highest-numbered unfinished paragraph above it.

## 4. Headings and titles

- 20pt for a section, 15pt for a subheading, 10pt for numbered clauses.
- A title sits on the number's baseline, after it. It may wrap to a further line at the same size, and the last word is often hyphenated.
- Some subheadings are only bold 10pt (`Compression belts`). Distinguish them from bold lead-ins such as `Main advantages:`, which are body text: a subtitle has at most four words and no trailing colon.
- Wrapped titles must not swallow the running header (`--header` words at x>480, y<110) or the page number (near x 290, y>790).

## 5. Joins and typography

- A line ending in `-` joins without a space, except compounds such as `cross-section` (short last word or capital next).
- This layout often breaks _before_ a hyphen, so a line starting with `-` and no space joins to the previous word with the hyphen kept. Only `- ` is a bullet.
- Bullets arrive as `•` or `-`; footnote markers as `**7**`, `7` or `⁷` depending on the run. Normalise markers to superscripts, merge `****` left by adjacent bold runs, and straighten `„can“` to `“can”`.
- A paragraph can start one line above its own number. Start the body after the last line above the number that ends in terminal punctuation, and end it at the next number's start.

## 6. Tables

- Short tables (strengths, sizes, seasons) are quickest transcribed by hand from a page dump.
- Multi-column cell tables (method / technique / advantages / disadvantages) need column clustering: group cells by x origin, merge wrapped lines per column, split rows on the first column's values.
- A colour-coded chart (planting seasons) has no text in its cells. Render the page to PPM with `mutool draw -F ppm -r 100`, read pixels in plain Python (no PIL), convert PDF points with `scale = width / 595.276`, and sample each cell centre against legend swatches sampled on the legend page. Take a majority over three to five y positions to defeat anti-aliasing, and state the symbol legend under the table.

## 7. Figures

Drop caption blocks from the flow and re-emit each as one italic note in place, e.g. `_[Figure 12: Minimum size of the planting pit. Not reproduced; see PDF page 24.]_`. The page is the printed folio, which is the PDF page minus one in this series. Clean hyphenation out of the caption, and attach the note to the nearest preceding clause, correcting by hand where position misleads.

## 8. Footnotes

Footnotes start in the bottom band, as a line of digits at x 108–132 below y≈650. Everything below that line on the page belongs to the footnote block until the page number; new numbers start new notes; continuation lines join. Place each note after the clause that carries its marker, never between a heading and its text.

## 9. Verify

- Compare every PDF line, normalised (Markdown stripped, hyphens removed, quotes and superscripts unified), against the Markdown. What remains should be table cells and quote variants only.
- Paragraphs starting in lowercase signal a bad split; repeated 12-grams signal duplicated text.
- Check that a translated edition has exactly the same heading numbers, one to one.

## 10. Finish

- Run `npx prettier --write` on the new files explicitly: `make format` covers only `AGENTS.md docs content`, not `static/documents`.
- Run `make format index`, then one build and one look at the affected file.

## Translations

Translate from the verified English, keep the numbering one to one, and draw terminology from an already translated standard in the same series. Mark the file as a translation in its `summary` and keep the English filename plus `-RU`.

## Traps

- A label's own line must be excluded from the next-label boundary, or every clause after the first comes out empty.
- Caption detection needs the colon: `Figure 26)` inside a sentence is not a caption, and treating it as one drops the whole paragraph.
- Table cells that sit in the gutter become clauses; exclude them with `--zones` before anything else.
- Skipping any block that merely _contains_ a caption can lose a whole paragraph; match on the block's first line.
- Numbers in a table (size classes, strengths) look exactly like clause numbers.
