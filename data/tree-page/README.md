# Roots & Routes (the tree page)

Ten views of the people in the archive who have died and whose death the archive can stand behind: hourglass, fan, whole-tree and close-family maps, Atlas map,
movements, kinship, place lanes, eras, lifespans, an Orphans tab, and the five animated views (Night sky, Ink ledger, Household, Generations, Where they
lived). **Retired as a page on 23 November 2026**: the Tree Canvas on recordatlas.org replaced it estate-wide, and `/roots/` now redirects to `/tree/`. What
stays is the bare viewer at `/roots/view.html` (noindex), the frame the kit's `PersonRootsViews` draws on a person's page (see "The person page" below), and the
data that feeds it.

| File | What it is | Edit by hand? |
|---|---|---|
| `tree.json` | people, parent links, years, places | no, generated |
| `place_map.json` | each place string with coordinates, country and Record Atlas id | no, generated (see below) |
| `place-additions.json` | place strings decided by hand, each with its reason | yes, with a reason |
| `atlas-data.json` | the Record Atlas slice: outlines, regimes, flags, events, collections | no, generated |
| `roots.html` | the viewer, served bare at `/roots/view.html` for the person-page frames (`roots.embed.html`, the fragment the retired `/roots/` page drew inside the site layout, is gone) | no, generated |
| `tree.report.json` | counts, the place strings still unresolved, the district-level places | read it |
| `people.ged`, `slugs.json` | intermediates, not committed (`*.ged` is ignored) | no |

## Rebuild

```bash
python3 tools/build-tree-page.py --accept-unique   # rebuild everything and run the page's own checks
python3 tools/build-tree-page.py --check           # exit 1 if the page is older than the data it was built from
```

Needs the Record Atlas checkout (`RECORD_ATLAS`, default `~/Projects/Family Projects/Record Atlas`), read only, including its GeoNames gazetteer. The skill's
scripts are vendored in `tools/tree-page/` (the family-tree-page skill, 1.7.5; the one local change is in `tree-views.template.html`: the "Not drawn yet" list shows only
rows that carry a page and are not living, a function named `LISTED` because the skill has its own `UND`), so CI and other sessions do not depend on `~/.claude`.

## Who is on the page, and who is not

The people are `site/src/data/register.json` (the register the person pages are drawn from, already reduced to a name for the living) and the twenty-six
hand-written people of the English line (`english-people.json`). The raw MyHeritage harvest is never read.

- **Never drawn:** anyone the register flags `living` or `bare` (the subject, named with his parents only); placeholders (a record that stands for nobody).
- **Drawn only with a death on record:** a person is drawn if the register has a year of death for them, or if the tree marks them deceased, they were born in
  1900 or earlier and they are related to someone who is drawn. A person with no death recorded who was born after 1900 is not drawn and is **not named
  anywhere**: `tree.report.json` holds a count. A surname-index entry with no relation and no death date is not drawn either.
- **No invented death.** Someone murdered or deported with no year of death recorded is not drawn (a year would have to be made up). Someone whose death the
  register calls "not documented" (deported, no date) is drawn with a death year taken from the deportation and marked as no year of death (`1884–?`), no place of
  death is claimed, and their last recorded residence is carried as the last stop of a route (no arrival year; the viewer calls it no place of death).
- **A place of death only where the record has one (1 December 2026, family-tree-page 1.7.4).** `dp` is the register's death event, or the place the archive's own
  correction of the death names where that differs (`DEATH_PLACE_AS_CORRECTED`, one person), or for the English line the place its `died` text names (`EN_PLACES`).
  Never the birth place, a burial place or a residence. Not drawn: a line whose only place is a burial, one worded as a registration ("registered at Hitchin"),
  and one the line says it does not know. Without a drawn place the person carries `dpu`; where the record names a place the map cannot show, `dpt` carries its
  words (none today). **Open question:** six English-line death places come from a death-index entry whose place is a registration district (St Olave Southwark,
  Hitchin); they are still drawn at the town of that name, as the line's `died` text gives them.
- **Estimated years are flagged.** `bye` ("c."): a birth estimated from a relative, given as approximate or doubted, or taken from a baptism. `dya` ("c."): a
  recorded year of death that is approximate, "before" or "between", from a burial, or one the line says it cannot settle (`EN_DEATH_YEAR_UNSURE`). `dye` ("?"):
  no year of death is recorded (the converter adds 75 years, the page says so). The same flags are written on the `undrawn` rows.
- **Full dates, `bd` and `dd` (added 16 November 2026, as TheLerena 78a663b9).** Optional per-person strings in `tree.json`, for the people the page draws only (so never a living
  or named-only person, never a placeholder). The value is the register's (or the English line's) own `born` / `died`, byte for byte, which is the string the person page prints.
  This archive prints `"Mar 15 1845"` / `"June 7 1884"` (month, day without padding, year; the register, month abbreviated or in full) and, in three dates, `"4 March 1922"`
  (day, month, year), not the `1882-02-22` or `1950-Mar-19` of the Lerena pilot; they are kept as printed. The field is present only when a day, a month and a year are all there:
  a year alone, `Jan 1967`, `Circa 1923`, `Before 1955`, a date with a `?` and a date followed by a place (`2 April 1963, Sasolburg`) get no field, and `by` / `dy` with `bye` / `dya` / `dye`
  carry those. Code: `full_date()` and `add_full_dates()` in `tools/build-tree-page.py`.
- **Corrections count, `cx` (added 16 November 2026).** Optional per-person integer in `tree.json`, >= 1, absent when there is none: how many corrections this archive has recorded about
  that person. A count only, never what a correction says. It is the length of the register record's own `corrections` list, the one the person page prints under "Corrected"
  (`tools/build-register.py` attaches a correction to a person by the person's id, no name matching), so it agrees with the page. A correction whose id is no register person's
  is on `/corrections/` and counted for nobody. Only drawn people carry it, so never a living one. Code: `add_correction_counts()` in `tools/build-tree-page.py`.
- **`undrawn`, for the Atlas Tree Canvas (added 17 November 2026).** The maps here draw only people with a place and a year; the canvas needs neither, so `tree.json` also carries `undrawn`:
  rows `{id, sex, given, sur, by, dy, bye, dya, dye, father, mother, spouse, kids}` (no place, no page) for the dead people the maps skip (surname-index entries, an undated or unplaced death,
  a death with no year: 27) and the placeholders (records that stand for nobody, drawn as "Unknown ...": 16). This page's own views ignore the key. Links point only at people in `people` or
  `undrawn`. **Not sent:** the 5 living and named-only people (the canvas reads a `living: true` row only from `people`, where a row needs a year and a place for this page's own views and
  checker; held for a decision), and the 61 people with no death recorded who are not long dead (named nowhere here). Code: `add_everyone_else()` in `tools/build-tree-page.py`.
- **`undrawn`, for the Atlas Tree Canvas (added 17 November 2026; David: every register person is on the canvas, so all 174 register people are either in `people` or in `undrawn`).**
  The maps here draw only people with a place and a year; the canvas needs neither. This page's own views and checker ignore the key. Two row shapes, no place and no page in either:
  `{id, sex, given, sur, by, dy, bye, dya, dye, father, mother, spouse, kids}` for the 27 dead people the maps skip (surname-index entries, an undated or unplaced death, a death with no
  year) and the 16 placeholders (records that stand for nobody, drawn as "Unknown ..." with `ph: true`); and `{id, sex, given, sur, father, mother, spouse, kids, living: true}`,
  NAME AND FAMILY ONLY, for the 5 living or named-only people and the 61 with no death recorded who are not long dead (David's yes, 17 November 2026). The named-only subject
  carries his parents only, as his page does. Links point only at people in `people` or `undrawn`. Because tree.json is embedded in the `/roots/view.html` page (noindex; the indexed `/roots/` page it used to sit in is gone), these names are
  in its data. Code: `add_everyone_else()` in `tools/build-tree-page.py`.
- **The English line's 79 relatives with no page of their own are not drawn**: they have no sex, no place and, mostly, no death on record.
- **Sex is only what the record holds.** Register people keep the register's own M or F; the English line's twenty-six take it from the line's own
  relation word (grandfather, great-grandmother). Nothing is read off a given name. A person with neither is written `U`, which the viewer (1.7.0) shows with
  neutral words (parent, child). Of the 91 drawn, 0 are unknown. A parent of unrecorded sex is not linked as father or mother.
- **Colour is the archive's own family** (`families.json`: the surname line a person is declared in), not a surname spelling. Which spellings are one name is the
  Record Atlas catalogue's to say; nothing here lists them.

## Places

Never guessed. In order: `place-additions.json` (a string decided by hand, with its reason); `data/era/ground.tsv` + `data/era/towns.tsv` (the archive's own
decision of the town for a string, and its hand point); the town `ground.tsv` names in its reason column; then the converter's rule (one Atlas place, and the
string names its country). A string whose first segment is a village in a Kreis is placed at the village only if the Atlas's GeoNames gazetteer has exactly one
place of that name within 40 km of the archive's point, and otherwise is drawn at the town and **named "village (near town)"**. The country is always the Atlas's
own `geo.country_of`. A person with no resolved birth place is drawn at a relative's birth place (the page says so) or not drawn.

## The person page

`site/src/pages/people/[slug].astro` uses the kit's `PersonPage`, but in **chart mode**; `PersonRootsViews` (slot `where`) is drawn only in story mode, which needs
a written life (`story` slot). This archive has none for register people, so no "Where they lived" frame is added to a person page. `roots-links.json` is
written already (the people the page draws), so adding the slot to a story-mode person later is one line.
