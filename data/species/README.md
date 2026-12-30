# Species of Yerevan

Sources: aggregated from multiple botanical and observation sources in [umonkey/plant-species](https://github.com/umonkey/plant-species) (including iNaturalist observations for Yerevan), combined with the curated selection maintained on `/guidelines/references/species/`.

Woody taxa only. Data is split into three CSV files matching the tables on `/guidelines/references/species/`, each sorted by `latin`:

- `trees.csv`: `tree` and `conifer` groups
- `shrubs.csv`: `shrub` group
- `climbers.csv`: `vine` group

## Columns

- `latin`: scientific name following iNaturalist taxonomy (required).
- `english`, `russian`, `armenian`: common names used in each language, with a descriptive translation where a language has no established name. The species table shows the Latin name plus the common name in the page's language.
- `group`: display bucket, not a taxonomic rank. `tree` and `conifer` render on the trees table, `shrub` on the shrubs table, and `vine` on the climbers table. Shrub covers prostrate and multi-stemmed woody plants at any height, including the low junipers.
- `height`, `width`: average dimensions of a mature specimen, in metres.
- `evergreen`: `true` on species that hold their foliage through a cold winter; empty means deciduous. Semi-evergreens that a Yerevan winter strips are left empty.
- `zone`: coldest USDA hardiness zone in which the species is normally hardy outdoors.
- `water`: WUCOLS IV water-use class: `vl` (very low), `l` (low), `m` (moderate), `h` (high). Describes the irrigation a species needs once established. Classes follow WUCOLS IV where the taxon is listed there, and native habitat or regional floras otherwise.
- `light`: shadiest exposure in which a species persists: `s` (full sun only), `sp` (sun or part shade), `p` (part shade), `f` (full shade). It is a floor rather than an optimum and is read against the canopy a site will carry in twenty years. Classes follow Ellenberg light values for European taxa, _Silvics of North America_ for North American taxa, and native habitat or regional floras otherwise.
- `shelter`: `true` marks a species that scorches in full summer sun and needs dappling or afternoon shade in Yerevan.
- `opals`: Ogren Plant Allergy Scale (`1` = least allergenic, `10` = most allergenic).
- `opals_basis`: records whether a score is for the species itself or for its genus. Internal only; not rendered on the page.
