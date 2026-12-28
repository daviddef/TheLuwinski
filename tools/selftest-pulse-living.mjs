// The living guard of /whats-new/ and its feed, tested with a MADE-UP fixture (no real person, living or dead, is named here).
//   node tools/selftest-pulse-living.mjs        (run from the repository root; needs site/node_modules, so after `npm ci`)
// It builds the archive's own guard (site/src/lib/pulse-living.js) from fixture register rows flagged the way tools/build-register.py flags them
// (`living` / `bare`), feeds the kit's buildPulse a fixture log whose rows are "found for" those people, and shows the people strip, the rows' own
// "found for" links, the was / now chips and the Atom feed never carry them; then plants the fault (no guard) and shows each of the same checks FAIL,
// so the test would notice if the guard were unwired. The real build is also checked by `npm run check:living` (checkliving.py over the built pages).
import assert from "node:assert/strict";
import { pathToFileURL } from "node:url";
import path from "node:path";
import fs from "node:fs";
const KIT = path.resolve(import.meta.dirname, "../site/node_modules/@daviddef/archive-kit/kit/lib");
const { buildPulse } = await import(pathToFileURL(path.join(KIT, "pulse.js")));
const { peopleOf, feedEntries, atomFeed } = await import(pathToFileURL(path.join(KIT, "wn.js")));
const { livingGuard, formsOf, isWithheld } = await import(pathToFileURL(path.resolve(import.meta.dirname, "../site/src/lib/pulse-living.js")));

// ---- the fixture: three made-up register people (two withheld, one not), the way the register flags them
const register = [
  { id: 1, slug: "wren-zzliving-1", name: "Wren Zzliving", first: "Wren", last: "Zzliving", living: true },
  { id: 2, slug: "otto-zzbare-2", name: "Otto Q. Zzbare", first: "Otto Q.", last: "Zzbare", bare: true },
  { id: 3, slug: "hedda-zzdead-3", name: "Hedda Zzdead (Zzgone)", first: "Hedda", last: "Zzdead" },
];
const g = livingGuard(register, 2026);
assert.deepEqual(g.paths, ["/people/wren-zzliving-1/", "/people/otto-zzbare-2/"], "only the flagged people are withheld");
assert.ok(!g.names.some((n) => /Hedda|Zzgone/.test(n)), "a person who is not flagged is not withheld");
assert.equal(g.cutoffYear, 1946, "the living line is this year minus 80");
assert.ok(g.names.includes("Wren Zzliving") && g.names.includes("Otto Zzbare"), "every recorded form of a withheld name");
assert.ok(isWithheld(register[0]) && isWithheld(register[1]) && !isWithheld(register[2]));
assert.deepEqual(formsOf({ name: "Hedda Zzdead (Zzgone)", first: "Hedda", last: "Zzdead" }), ["Hedda Zzdead", "Hedda Zzgone"], "forms: the name without brackets, and the bracketed form in place of the surname");
assert.deepEqual(formsOf({ name: "Wren", first: "Wren" }), [], "a bare given name is never a name");

const LIVE = ["/people/wren-zzliving-1/", "Wren Zzliving"], BARE = ["/people/otto-zzbare-2/", "Otto Zzbare"], DEAD = ["/people/hedda-zzdead-3/", "Hedda Zzdead"];
const searched = [
  { when: "2026-12-20", outcome: "found", src: "Fixture Archive: Book 1", what: "Read the entry for the family.", for: [LIVE, DEAD], ev: [["/people/hedda-zzdead-3/", "Hedda Zzdead"]] },
  { when: "2026-12-19", outcome: "found", src: "Fixture Archive: Book 2", what: "A second entry.", for: [BARE] },
  { when: "2026-12-18", outcome: "found", src: "Fixture Archive: Book 3", what: "A third entry.", for: [DEAD] },
];
// a correction whose chips name a withheld person, and one whose chip carries a year on or after the living line (1946)
const corrections = [
  { when: "2026-12-17", what: "A chip that names a withheld person", wasChip: "Wren Zzliving, born earlier", nowChip: "a plain claim" },
  { when: "2026-12-16", what: "A chip with a young year", wasChip: "an old claim", nowChip: "born 1950" },
  { when: "2026-12-15", what: "A fine chip", wasChip: "was 1874", nowChip: "now 1873" },
];
const WITHHELD_TEXT = /Zzliving|Zzbare|zzliving|zzbare|1950/;
const run = (living) => {
  const pulse = buildPulse({ searched, corrections, living, today: "2026-12-28" });
  const strip = peopleOf(pulse.entries, pulse.guard);                       // the "People this period" strip
  const rows = pulse.entries.flatMap((e) => (e.people && e.people.list) || []); // each row's own "found for" chips
  const chips = pulse.entries.filter((e) => e.kind === "corrected").map((e) => `${e.wasChip}|${e.nowChip}`);
  const items = feedEntries(pulse, { guard: pulse.guard, at: (e) => "https://example.test/whats-new/#d" + e.iso });
  const xml = atomFeed(items, { site: "https://example.test/", title: "Fixture", subtitle: "x", self: "https://example.test/whats-new.atom", page: "https://example.test/whats-new/" });
  return { pulse, strip, rows, chips, items, xml };
};

// ---- with the guard: nobody withheld is shown anywhere
const a = run(g);
assert.deepEqual(a.strip.map(([h]) => h), [DEAD[0]], "the strip holds only the person who is not withheld");
assert.ok(!JSON.stringify(a.rows).match(WITHHELD_TEXT), "no row's own 'found for' links name a withheld person");
assert.ok(!a.chips.join("\n").match(WITHHELD_TEXT), "no chip names a withheld person or carries a year on or after the living line: " + a.chips.join(" / "));
assert.ok(a.chips.includes("was 1874|now 1873"), "an ordinary chip pair is kept");
assert.ok(!a.xml.match(WITHHELD_TEXT) && !JSON.stringify(a.items).match(WITHHELD_TEXT), "the feed names nobody withheld");
assert.ok(a.xml.includes("<feed") && a.items.length >= 3, "the feed still has its entries (" + a.items.length + ")");
assert.ok(a.strip.length === 1 && a.pulse.guard && !a.pulse.guard.empty, "the page's guard is the archive's, not empty");

// ---- the planted fault: with no guard the same fixture DOES show them (so the checks above can fail)
const b = run(undefined);
assert.ok(b.strip.some(([h]) => h === LIVE[0]) && b.strip.some(([h]) => h === BARE[0]), "without the guard the strip shows them (the test can fail)");
assert.ok(b.chips.join("\n").match(/Zzliving/) && b.chips.join("\n").match(/1950/), "without the guard the chips show them");

// ---- the archive's real guard builds from the real register, without naming anyone here
const real = JSON.parse(fs.readFileSync(path.resolve(import.meta.dirname, "../site/src/data/register.json"), "utf8"));
const rg = livingGuard(real.people);
const flagged = real.people.filter((p) => p.living === true || p.bare === true).length;
assert.equal(rg.paths.length, flagged, "one withheld page per flagged person in the register");
assert.ok(flagged > 0 && rg.names.length >= flagged, "the real register withholds people, and the guard has their names");
console.log(`selftest-pulse-living: ok (fixture: strip ${a.strip.length}, feed ${a.items.length} entries, guard shown to fail unwired; real register: ${flagged} withheld, ${rg.names.length} name forms, cutoff ${rg.cutoffYear})`);
