/* «WHAT WAS HAPPENING AROUND THEM» (kit PersonWorldAround, slot "world"): the mass-death events the Record Atlas dates and places at a
   place a person is DATED at, in the years they could have been there. The question is the kit's (lib/personstory.js eventsAroundStops);
   this file only says which places this archive dates a person at, and it is deliberately strict:

   - a place is a stop only where the archive's own record gives a PLAIN DATE for it ("1960", "Dec 6 1960", "12 March 1960": the kit's
     plainYear refuses "From 1933", "Circa 1860", "Before 1955", "June 28 1877?"), taken from the first comma part of the place
     ("Johannesburg, Transvaal, South Africa" is Johannesburg), the way the Atlas slice names its places;
   - the first stop is the first DATED place, and the window starts there: the person is never put at a place before the record says so
     (a birth with no place leaves the birth year unused);
   - a death or burial place with no plain date comes last with no year: the kit then draws what it touches as «may overlap»;
   - the window runs to the death year where the archive holds an exact one (no «before» or «circa»), else to the last dated place;
   - nobody is computed for here who is living, a placeholder, or on a noindex page: the caller does not ask, and this file never reads
     them (the kit's PersonPage would not draw the slot for them either).
   Nothing is written that the data does not hold: a person with no dated place in the Atlas slice gets no section at all. */
import { eventsAroundStops } from '@daviddef/archive-kit/lib/personstory.js';
import { plainYear } from '@daviddef/archive-kit/lib/era.js';
import slice from '../../../data/tree-page/atlas-data.json';
import events from '../data/atlas-events.json';
import { dayFirst, yearOf, lifePlace } from './eraplace.js';

const firstPart = (place) => String(place ?? '').split(',')[0].trim();
const plainOf = (date) => { const d = dayFirst(date); return plainYear(d, yearOf(d)); };

/* dated: [{ name, year }] in any order; tail: a final place with no year, or null. -> the kit's stops, born, end */
export function stopsOf(dated, tail = null, deathYear = null) {
  const items = dated.map((d, i) => ({ ...d, i })).filter((d) => d.name && Number.isInteger(d.year)).sort((a, b) => a.year - b.year || a.i - b.i);
  if (!items.length) return null;
  const stops = [];
  for (const d of items) if (!stops.length || stops[stops.length - 1].name !== d.name) stops.push({ name: d.name, from: d.year });
  const last = items[items.length - 1].year;
  if (tail && tail !== stops[stops.length - 1].name) stops.push({ name: tail, from: null });
  return { stops, born: stops[0].from, end: Number.isInteger(deathYear) && deathYear >= last ? deathYear : last };
}

function ask(s) {
  if (!s) return [];
  return eventsAroundStops(s.stops, s.born, s.end, slice, events);
}

/* a register person (src/data/register.json): facts [{ t, date, place }], by / dy with byq / dyq set when the year is not exact */
export function worldForRegister(reg) {
  const dated = [];
  let tail = null;
  for (const f of reg.facts || []) {
    const name = firstPart(f.place);
    if (!name) continue;
    const year = plainOf(f.date);
    if (year !== null) { dated.push({ name, year }); continue; }
    if (/^(Death|Burial)\b/.test(f.t || '') && !f.date) tail = name;   // a place of death with no date at all
  }
  const exactDeath = Number.isInteger(reg.dy) && !reg.dyq ? reg.dy : null;
  return ask(stopsOf(dated, tail, exactDeath));
}

/* an English-line person (src/data/english-people.json): born and died are prose, and only «<plain date>, <one place>» is read (lifePlace) */
export function worldForEnglish(p) {
  const dated = [];
  for (const text of [p.born, p.died]) {
    const lp = lifePlace(text);
    const year = lp ? plainOf(lp.date) : null;
    if (lp && year !== null) dated.push({ name: firstPart(lp.place), year });
  }
  const d = lifePlace(p.died);
  return ask(stopsOf(dated, null, d ? plainOf(d.date) : null));
}
