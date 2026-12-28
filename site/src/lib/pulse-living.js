/* The living guard for What's new (kit/docs/whats-new.md, "Version 3", items 3 and 4): who the archive withholds, as the one object buildPulse({ living }) asks.

   THE SOURCE IS THE ARCHIVE'S OWN, never a list typed here. The register (src/data/register.json) is written by tools/build-register.py from the kit's one living
   rule (kit/tools/living_rule.py) and flags every person the archive withholds: `living` (born 80 years ago or less, no death recorded) or `bare` (the
   named-only subject). That is the same pair src/lib/people.js reads (isLivingRecord) to draw a living person's page with a name and relationships only, and the same
   pair tools/build-living-list.py reads for the build-time name linker. So a person this guard withholds is exactly a person whose page is a living page.

   WHAT IT GIVES buildPulse: `paths` and `slugs` (their pages, /people/<slug>/), `names` (each recorded form of the name, two words or more: a bare given name is never a
   name, as in build-living-list.py), and `cutoffYear` (the kit's living line, this year minus 80: a was/now chip carrying a year on or after it is dropped).
   A person on the guard is left out of the people strip, the chips, the "found for" links and the feed. Pure: no I/O, no top-level await, so tools/selftest-pulse-living.mjs
   can run it in plain node with made-up people. */
import { cutoffYear } from "@daviddef/archive-kit/lib/person.js";

/* the register's classification (src/lib/people.js isLivingRecord is the same two flags) */
export const isWithheld = (r) => !!r && (r.living === true || r.bare === true);

const clean = (s) => String(s == null ? "" : s).replace(/\s+/g, " ").trim();

/* every form of one person's name, as tools/build-names-index.py register_forms() makes them: the name without its brackets, the bracketed form in place of the surname,
   and first given name + surname. Two words or more only. */
export function formsOf(p) {
  const name = clean(p.name);
  const paren = [...name.matchAll(/\(([^)]*)\)/g)].map((m) => clean(m[1])).filter(Boolean);
  const bare = clean(name.replace(/\([^)]*\)/g, " "));
  const out = [bare];
  const toks = bare.split(" ");
  for (const x of paren) out.push([...toks.slice(0, -1), x].join(" "));
  const first = clean(p.first), last = clean(p.last);
  if (first && last) {
    const g = first.split(" ")[0];
    out.push(g + " " + last);
    for (const x of paren) out.push(g + " " + x);
  }
  return [...new Set(out)].filter((f) => f.split(" ").length >= 2);
}

export function livingGuard(people, todayYear = null) {
  const held = (Array.isArray(people) ? people : []).filter(isWithheld);
  const slugs = held.map((p) => p.slug).filter(Boolean);
  return {
    paths: slugs.map((s) => `/people/${s}/`),
    slugs,
    names: [...new Set(held.flatMap(formsOf))],
    cutoffYear: cutoffYear(todayYear),
  };
}
