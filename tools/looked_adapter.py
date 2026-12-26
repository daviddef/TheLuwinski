# -*- coding: utf-8 -*-
"""Luwinski's adapter for the Archive Kit's tools/build_looked.py («Where we have looked», the #looked section of a person page).

    python3 site/node_modules/@daviddef/archive-kit/kit/tools/build_looked.py --root . --adapter tools/looked_adapter.py     (needs the Record Atlas checkout, read-only)

What it reads:
  site/src/data/searched.json    the search register: {title, dek, rows:[{src, what, when, outcome, tags[], url, key, ...}]}. Luwinski's outcome words are the Kit's
                                 own (yield, nothing, pending, blocked) plus `nil`, which is the same claim as `nothing` (a search made, nothing found) and is
                                 drawn the same way; every row has one of these, so nothing is dropped. `partial` is not a word this register uses.
  site/src/data/register.json    the people the register holds (174: the family proper, the surname index, the people found in a register). A person's places
                                 are the `place` of each of their facts. Placeholders (a record that stands for nobody) and the living are NOT people here: a
                                 placeholder has no page section and a living person's page never has one.
  site/src/data/english-people.json   the twenty English-line ancestors (hand-written); their places are the parts of `born` and `died` that are not a date.
  site/src/data/families.json    the surname families (slug, name).
  data/tree-page/atlas-data.json and place_map.json   the Atlas volumes by place, and where each place is.

THE LIVING GUARD. A register row whose text names a living person is refused. Who is living is this archive's own reckoning, not a list kept here:
  1. the living list tools/build-living-list.py writes (private/living.json, names only, from the private harvest feed AND the register; the list named by
     $LUWINSKI_LIVING when that is set), and
  2. every register person flagged `living` or `bare` (the register's own flags, from the kit's one definition of who is living).
Both are read here ONLY to refuse a row; neither is published, and neither is an INPUT the build hashes (CI cannot see the first). If the first is absent the
adapter says so and builds with the second alone, which is NOT the full guard (it lacks the held-out people): do not publish such a build.

«nothing» is only ever drawn as «looked, nothing found» where the Atlas catalogue's `cover` would exit 0 for the spellings the row itself names; otherwise
the Kit draws it «not under every spelling» or «unknown».
"""
import io, json, os, re

OUT = "site/src/data/looked.json"
INPUTS = ["site/src/data/searched.json", "site/src/data/register.json", "site/src/data/english-people.json", "site/src/data/families.json",
          "data/tree-page/atlas-data.json", "data/tree-page/place_map.json"]
PLACE_ALIAS = {}
NOT_WANTED = ()
_OUTCOME = {"yield": "yield", "nothing": "nothing", "nil": "nothing", "partial": "partial", "blocked": "blocked", "pending": "pending"}


def _jl(root, rel):
    with io.open(os.path.join(root, rel), encoding="utf-8") as fh:
        return json.load(fh)


def places_of_text(s):
    """The places in a free-text life line: «Q3 1889, St Olave, Bermondsey» -> St Olave, Bermondsey. A comma part with a digit is a date, not a place.
    (src/lib/looked.js does the same for the page: keep the two alike.)"""
    out = []
    for part in str(s or "").split(","):
        part = part.strip()
        if part and not re.search(r"\d", part) and part.lower() not in ("not established", "unknown"):
            out.append(part)
    return out


def last_word(name):
    w = str(name or "").replace("\u2019", "'").split()
    return w[-1] if w and any(c.isalpha() for c in w[-1]) else ""


def _living_names(root, reg):
    names = []
    path = os.environ.get("LUWINSKI_LIVING") or os.path.join(root, "private", "living.json")
    if os.path.exists(path):
        with io.open(path, encoding="utf-8") as fh:
            names += [n for n in (json.load(fh).get("names") or []) if isinstance(n, str)]
    else:
        print("  NOTE  the living list (%s) is not here: only the register's living flags guard the rows; do not publish this build" % path)
    for p in reg:
        if p.get("living") is True or p.get("bare") is True:
            for k in ("name",):
                if p.get(k):
                    names.append(p[k])
    return sorted(set(names))


def load(root):
    S = _jl(root, "site/src/data/searched.json")
    rows = []
    for r in S["rows"]:
        out = _OUTCOME.get(r.get("outcome"))
        if out is None or not r.get("src"):
            continue
        rows.append({"src": r.get("src") or "", "what": r.get("what") or "", "when": r.get("when") or "", "outcome": out,
                     "tags": [str(t) for t in (r.get("tags") or [])], "url": r.get("url") or "", "waypoint": r.get("waypoint") or "", "key": r.get("key") or ""})
    reg = _jl(root, "site/src/data/register.json")["people"]
    people = []
    for p in reg:
        if p.get("placeholder") or p.get("living") is True or p.get("bare") is True:
            continue
        places = [f.get("place") for f in (p.get("facts") or []) if f.get("place")]
        people.append({"surname": p.get("last") or last_word(p.get("name")), "places": places})
    for e in _jl(root, "site/src/data/english-people.json")["people"]:
        people.append({"surname": last_word(e.get("name")), "places": places_of_text(e.get("born")) + places_of_text(e.get("died"))})
    fams = [{"slug": f["slug"], "label": f.get("name") or f["slug"]} for f in _jl(root, "site/src/data/families.json")["families"] if f.get("slug")]
    return {"rows": rows, "holdings": [], "people": people, "families": fams, "living_names": _living_names(root, reg),
            "atlas_places": _jl(root, "data/tree-page/atlas-data.json")["places"], "place_map": _jl(root, "data/tree-page/place_map.json")}
