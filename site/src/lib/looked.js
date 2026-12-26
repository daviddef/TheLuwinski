/* «WHERE WE HAVE LOOKED» (kit PersonLooked, slot "looked"): the searches in the search register made for a person's surname at the places their record
   holds, with the verdict of each, and the volumes the Record Atlas lists there that nobody has opened for the name. The matching is the kit's
   (lib/lookedfor.js); this file only says what a person of THIS archive is: their surname and their places. It must read a person the way
   tools/looked_adapter.py does when it builds looked.json (that file decides which tags are surnames and places), so the two are kept alike:

   - the register's people: the surname is `last` (the last word of the name when it is empty), the places are the `place` of each fact;
   - the English line's people (hand-written): the surname is the last word of the name, the places are the parts of `born` and `died` that are not
     a date (a comma part with a digit in it is a date: «Q3 1889, St Olave, Bermondsey» holds St Olave and Bermondsey);
   - the years are the born and died years (a person with a birth year and no death is taken to 80 years on, the kit's default).
   Called only for a person who has died and whose page is indexed (the page decides that, as it does for the world section); never for the living. */
import looked from '../data/looked.json';
import { makeLookedFor, firstYear, DEFAULT_OUTCOMES } from '@daviddef/archive-kit/lib/lookedfor.js';

const lastWord = (name) => { const w = String(name ?? '').replace(/\u2019/g, "'").split(/\s+/).filter(Boolean); const x = w[w.length - 1] || ''; return /[A-Za-z\u00C0-\u024F]/.test(x) ? x : ''; };
const placesOfText = (s) => String(s ?? '').split(',').map((x) => x.trim()).filter((x) => x && !/\d/.test(x) && !/^(not established|unknown)$/i.test(x));

const lf = makeLookedFor(looked, {
  surnames: (x) => [x.last || lastWord(x.name)],
  places: (x) => (Array.isArray(x.facts) ? x.facts.map((f) => f.place) : [...placesOfText(x.born), ...placesOfText(x.died)]),
  years: (x) => {
    const by = firstYear(Array.isArray(x.facts) ? x.by : x.born), dy = firstYear(Array.isArray(x.facts) ? x.dy : x.died);
    return by != null ? [by, dy != null ? dy : by + 80] : null;
  },
});

export const lookedFor = lf.lookedFor;
export const LOOKED_OUTCOMES = DEFAULT_OUTCOMES;
