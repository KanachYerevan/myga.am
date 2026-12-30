// Species of Yerevan: print edition.
//
// Build with `make pdf`, which runs:
//
//     typst compile --root . templates/pdf/species.typ dist/species.pdf
//
// The document is generated from data/species/{trees,shrubs,climbers}.csv, the
// same files the website reads through templates/shortcodes/species_table.html.
// Nothing is duplicated here: add a species to the CSV and it appears in the
// PDF on the next build.
//
// The sections mirror the website: the trees table carries both the tree and
// conifer groups, then shrubs, then climbers (the `vine` group). Rows are
// sorted by Latin name rather than trusting file order.
//
// Type is DejaVu Sans Condensed. Armenian is the constraint: it is the only
// family installed here that covers Armenian, Cyrillic and the Latin
// typographic marks used in the cells, and the condensed face keeps the rows
// in a printable number of pages. The stretch is selected rather than the
// family name, because Typst exposes "DejaVu Sans Condensed" as the same
// family at 87.5% width.
//
// Everything the reader needs to interpret the columns sits in the legend on
// the first page, taken from data/species/README.md and the
// "Understanding the data" list on /guidelines/references/species/.

#let load-csv(path) = {
  let rows = csv(path)
  let headers = rows.first()
  rows.slice(1).map(r => {
    let entry = (:)
    for (i, h) in headers.enumerate() {
      let val = r.at(i)
      if val != "" {
        entry.insert(h, if h == "zone" { float(val) } else { val })
      }
    }
    entry
  })
}

#let species = (
  ..load-csv("/data/species/trees.csv"),
  ..load-csv("/data/species/shrubs.csv"),
  ..load-csv("/data/species/climbers.csv"),
)

// Yerevan is USDA zone 7b; a rating above this is marked marginal on the site.
#let site-zone = 7

// Read by the running header. Updated before each page break, so the header
// resolves to the section that starts on the page below it.
#let section-name = state("section-name", "Trees")

#set document(title: "Plant Species for Yerevan", author: "Kanach Yerevan")

#set page(
  paper: "a4",
  flipped: true,
  margin: (x: 1.2cm, top: 1.5cm, bottom: 1.4cm),
  header: context {
    // The masthead stands in for the header on the first page.
    if counter(page).get().first() > 1 {
      set text(size: 7.5pt, fill: luma(110))
      grid(
        columns: (1fr, auto),
        align(left)[Plant Species for Yerevan],
        align(right)[#section-name.get()],
      )
    }
  },
  footer: context {
    set text(size: 7.5pt, fill: luma(110))
    align(center)[#counter(page).display("1 / 1", both: true)]
  },
)

#set text(font: "DejaVu Sans", stretch: 87.5%, size: 8.5pt, hyphenate: false)
#set par(justify: false, leading: 0.55em)

#show heading.where(level: 1): it => block(above: 12pt, below: 4pt)[
  #text(size: 15pt, weight: "bold", tracking: -0.1pt)[#it.body]
  #v(-4pt)
  #line(length: 100%, stroke: 0.8pt + luma(70))
]

// Missing values print as an en dash rather than an empty cell, so a reader
// can tell "no published score" from a formatting accident.
#let cell(value) = if value == none { "–" } else { str(value) }

#let field(entry, key) = if key in entry { entry.at(key) } else { none }

#let row(entry) = (
  [#emph(entry.at("latin"))],
  cell(field(entry, "english")),
  cell(field(entry, "russian")),
  cell(field(entry, "armenian")),
  cell(field(entry, "height")),
  cell(field(entry, "width")),
  if "evergreen" in entry { "✓" } else { "" },
  cell(field(entry, "zone")) + if "zone" in entry and entry.at("zone") > site-zone { "*" } else { "" },
  upper(cell(field(entry, "water"))),
  upper(cell(field(entry, "light"))) + if "shelter" in entry { "†" } else { "" },
  cell(field(entry, "opals")),
)

#let section(title, definition, groups) = {
  let entries = species
    .filter(entry => groups.contains(entry.at("group")))
    .sorted(key: entry => entry.at("latin"))

  heading(level: 1, outlined: false)[
    #title#h(0.5em)#text(size: 9.5pt, weight: "regular", fill: luma(100))[#entries.len() taxa]
  ]
  par(leading: 0.45em)[#text(size: 8.5pt, style: "italic", fill: luma(80))[#definition]]

  v(3pt)

  set text(size: 8pt)

  table(
    columns: (
      5.4cm, 4.7cm, 5.6cm, 5.4cm,
      0.9cm, 0.9cm, 0.7cm, 0.9cm, 1.1cm, 0.9cm, 0.7cm,
    ),
    align: (left, left, left, left, right, right, center, right, center, center, right),
    inset: (x: 3pt, y: 2.2pt),
    // Hairlines between rows only: vertical rules would fork the eye across
    // twenty-seven centimetres of table.
    stroke: (x, y) => (
      top: if y == 0 { 0.8pt + luma(70) } else { 0.25pt + luma(205) },
    ),
    fill: (x, y) => if calc.odd(y) { rgb("#f4f6f2") } else { none },
    table.header(
      [*Latin name*], [*English*], [*Russian*], [*Armenian*],
      [*H*], [*W*], [*E*], [*Z*], [*WU*], [*L*], [*O*],
    ),
    ..entries.map(row).flatten(),
  )
}

// ---------------------------------------------------------------------------
// Masthead and legend

#text(size: 21pt, weight: "bold", tracking: -0.2pt)[Plant Species for Yerevan]

#v(1pt)
#text(size: 10.5pt, fill: luma(70))[Trees, shrubs and climbers for a hotter, drier city]

#v(4pt)
#let trees = species.filter(entry => entry.at("group") in ("tree", "conifer")).len()
#let shrubs = species.filter(entry => entry.at("group") == "shrub").len()
#let vines = species.filter(entry => entry.at("group") == "vine").len()
#text(size: 8.5pt, fill: luma(90))[
  #species.len() taxa · #trees trees · #shrubs shrubs · #vines climbers ·
  names in English, Russian and Armenian
]

#v(8pt)

#block(
  width: 100%,
  fill: rgb("#f4f6f2"),
  stroke: 0.5pt + luma(195),
  inset: (x: 8pt, y: 6pt),
  radius: 2pt,
)[
  #set text(size: 7.6pt)
  #set par(leading: 0.5em)
  #grid(
    columns: (1fr, 1fr),
    column-gutter: 16pt,
    row-gutter: 3.5pt,
    [*H, W* — average height and width of a mature specimen, in metres. For climbers, H is the height reached on a support and W the spread along it.],
    [*E* — ✓ marks a species that holds its foliage through winter; an empty cell means deciduous.],
    [*Z* — coldest USDA hardiness zone in which the species is hardy outdoors. Yerevan is 7b, so 7 or lower survives, 8 is marginal, and \* marks a species rated warmer than the city.],
    [*WU* — irrigation a species needs once established, on the WUCOLS IV scale: very low, low, moderate or high.],
    [*L* — shadiest exposure in which a species persists: S full sun only, SP sun or part shade, P part shade, F full shade. † marks a species that scorches in full summer sun here.],
    [*O* — Ogren Plant Allergy Scale, from 1 (least allergenic) to 10 (most). A dash means no published score was found.],
  )
]

#v(6pt)
#text(size: 7.6pt, fill: luma(90))[
  Species records from #link("https://www.inaturalist.org/places/erevan")[iNaturalist], retrieved 12 November 2026. Names follow iNaturalist taxonomy.
]

#v(6pt)

// ---------------------------------------------------------------------------
// Sections. The state update goes before the break so that the running header
// of the new page already shows the section that page opens.

#section(
  "Trees",
  [A tree here means anything that lifts a crown on a trunk, conifers included.],
  ("tree", "conifer"),
)

#section-name.update("Shrubs")
#pagebreak()

#section(
  "Shrubs",
  [A shrub branches from the base rather than lifting a single crown on a trunk, and most keep their leaves down to the ground.],
  ("shrub",),
)

#section-name.update("Climbers")
#pagebreak()

#section(
  "Climbers",
  [A climber needs something to hold: a wall, a pergola, a trunk, a railing. Here H is the height reached on a support and W the spread along it.],
  ("vine",),
)
