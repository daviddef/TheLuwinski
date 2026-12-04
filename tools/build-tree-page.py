#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Roots & Routes: the tree page for this archive, built from this archive's own committed data.

    python3 tools/build-tree-page.py            # rebuild data/tree-page/ (tree.json, atlas-data.json, roots.html) and site/public/roots-links.json
    python3 tools/build-tree-page.py --check    # exit 1 if the page is older than the data it was built from

WHERE THE PEOPLE COME FROM. There is no committed GEDCOM and no people.json. The people are the two published files the person pages are drawn from:
site/src/data/register.json (the register: the family proper, the surname index, the people found in a register; written by tools/build-register.py with the
living already reduced to a name) and site/src/data/english-people.json (the twenty-six hand-written people of the English line). They are turned into a small
GEDCOM (data/tree-page/people.ged, not committed) and handed to the family-tree-page skill's converter, vendored in tools/tree-page/.

WHO IS DRAWN. This archive's living standard (README, kit/tools/living_rule.py) is kept, and this page is STRICTER than it. A person is drawn only if
  - the register does not flag them living or named-only (`living`, `bare`) and they are not a placeholder (a record that stands for nobody), AND
  - their death is recorded (a death year or date in the register), OR the tree marks them deceased and they were born in 1900 or earlier.
A person with no death recorded who was born after 1900, or with no birth year at all and no death, is NOT drawn, and is not listed by name either: the
report holds a count. Nobody with `no_death_recorded` is drawn on the strength of a birth year alone. The converter then adds its own floor (no death and
born in the last 110 years: not drawn). The English line is drawn only for its twenty-six hand-written people (all born before 1900); the 79 relatives it
names without a page of their own have no sex, no place and, mostly, no death, and are not drawn. The raw register harvest is never read.

A PLACE OF DEATH AND AN EXACT YEAR ARE STATED ONLY WHERE THE RECORD HAS THEM (family-tree-page 1.7.4). A place of death comes from the register's death event (or, where
the archive's correction of the death names another place, from the correction: DEATH_PLACE_AS_CORRECTED), or from the English line's `died` text (EN_PLACES). Never from
a burial, a residence or a birth place. With none, tree.json says `dpu` (and `dpt` where the record names one the map cannot place). A year the record gives as approximate,
bounded ("before", "between") or from a burial or baptism is `bye` / `dya` ("c."); `dye` ("?") means only that no year of death is recorded.

COLOUR is the archive's own family (site/src/data/families.json: the surname line a person is declared in), not a surname spelling. Which spellings are one
name is the Record Atlas catalogue's to say (surname-variants skill); this builder keeps no list of them and the catalogue's `sk` key is not used.

PLACES are never guessed. Each place string, as printed, is resolved in this order, and the first that applies wins:
  1. data/tree-page/place-additions.json "places" (a string decided by hand, with its reason);
  2. data/era/ground.tsv + data/era/towns.tsv (the archive's own decision of the town for a string, with the archive's hand point). A string whose first
     segment is not the town itself (a village in a Kreis) is placed at the village if the Atlas's GeoNames gazetteer has exactly one place of that name
     in that country within 40 km of the archive's point, and otherwise is named "<village> (near <town>)" at the town's point and says so;
  3. place-additions.json "by_ground_town": the town the archive's ground.tsv names in its reason column for a string it left without a point;
  4. the converter's own rule: a Record Atlas place that is the single match for the first segment AND whose country the string names.
The country is always the Atlas's own geo.country_of on the point. Anything unresolved is listed in tree.report.json; a person with no resolved birth place
is drawn at a relative's birth place (said on the page) or, with no relative placed, not drawn. The Record Atlas is only ever read.
"""
import argparse, collections, datetime, gzip, hashlib, io, json, math, os, re, subprocess, sys, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "site", "src", "data")
OUT = os.path.join(ROOT, "data", "tree-page")
ERA = os.path.join(ROOT, "data", "era")
TP = os.path.join(ROOT, "tools", "tree-page")
EXT = os.path.join(TP, "painted-lines.ext.html")
HOST = "luwinski.defranceski.com"
ATLAS_CANDIDATES = [os.environ.get("RECORD_ATLAS", ""), os.path.expanduser("~/Projects/Family Projects/Record Atlas"),
                    os.path.join(os.path.dirname(ROOT), "Record Atlas")]
INPUTS = ["register.json", "english-people.json", "families.json"]
LONG_DEAD = 1900     # born in or before this year, marked deceased by the tree, no death date: still drawn
MONTHS = {m: 1 for m in ("jan january feb february mar march apr april may jun june jul july aug august sep sept september oct october nov november dec december").split()}
# A FULL date is a day, a month and a year and nothing else, in a shape this archive's pages print: "Mar 15 1845" / "June 7 1884" (month, day, year; the register)
# or "4 March 1922" (day, month, year); or the ISO "1882-02-22". A year, a month and year ("Jan 1967"), "Circa ...", "Before 1955", a "?" and a date followed by a place
# are NOT full dates and get no field.
FULLDATE = (re.compile(r"^([A-Z][a-z]+) (\d{1,2}) (\d{4})$"), re.compile(r"^(\d{1,2}) ([A-Z][a-z]+) (\d{4})$"), re.compile(r"^\d{4}-\d{2}-\d{2}$"))
def full_date(s):
    s = str(s or "")
    m = FULLDATE[0].match(s)
    if m: return m.group(1).lower() in MONTHS and 1 <= int(m.group(2)) <= 31
    m = FULLDATE[1].match(s)
    if m: return m.group(2).lower() in MONTHS and 1 <= int(m.group(1)) <= 31
    return bool(FULLDATE[2].match(s))
NOW = datetime.date.today().year
# Is a date, as the record prints it, anything but an exact year: qualified, doubted, bounded or one of two years? Only the part before the first comma or semicolon is
# read (what follows is place and circumstance: «deported to ...»). The converter is given such a year as «ABT 1923», so it writes `bye` / `dya` itself.
APPROX = re.compile(r"\?|\bc\.|\b(abt|about|circa|est|cal|bef|before|aft|after|bet|between|um|probably|possibly)\b|\b(1[5-9]\d\d|20\d\d)\s*(or|[-–/])\s*(1[5-9]\d\d|20\d\d)\b", re.I)
def approx(s): return bool(APPROX.search(re.split(r"[,;]", str(s or ""))[0]))
# The register's `died` says no death is on record (a deportation year stands in): no place of death is claimed and the year is not a year of death.
NOT_DOCUMENTED = re.compile(r"not documented", re.I)
# Where the archive's correction of a death names the place, it outranks the family tree's death event. The words must still be in the register's `died`, or the build stops.
DEATH_PLACE_AS_CORRECTED = {
    "9500002": "Gulpilhares, Vila Nova de Gaia",     # death certificate, supplied 27 September 2026; the tree's death event says Porto
}

def jl(path): return json.load(io.open(path, encoding="utf-8"))
def run(args):
    print("$", " ".join(os.path.relpath(a, ROOT) if os.path.isabs(a) and a.startswith(ROOT) else a for a in args)); r = subprocess.run(args)
    if r.returncode: sys.exit(r.returncode)
def inputs_hash():
    h = hashlib.sha1()
    for n in INPUTS: h.update(io.open(os.path.join(DATA, n), "rb").read())
    for n in ("tree-views.template.html", "painted-lines.ext.html", "gedcom_to_tree.py"): h.update(io.open(os.path.join(TP, n), "rb").read())
    h.update(io.open(os.path.abspath(__file__), "rb").read())
    for f in (os.path.join(ERA, "ground.tsv"), os.path.join(ERA, "towns.tsv"), os.path.join(OUT, "place-additions.json")):
        if os.path.exists(f): h.update(io.open(f, "rb").read())
    return h.hexdigest()[:16]
def atlas_path():
    for c in ATLAS_CANDIDATES:
        if c and os.path.exists(os.path.join(c, "data", "places.json")): return c
    sys.exit("Record Atlas checkout not found (set RECORD_ATLAS)")

def fold(s):
    s = str(s or "").replace("ł", "l").replace("Ł", "L").replace("đ", "d").replace("Đ", "D").replace("ø", "o")
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()).strip()
def km(a, b, c, d):
    p = math.pi / 180; x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))

# ---------------------------------------------------------------- who is drawn
RELBAND = {"His father": "p", "Her father": "p", "His mother": "p", "Her mother": "p", "Her parent": "p",
           "His wife": "s", "Her husband": "s", "His ex-wife": "s", "Her ex-husband": "s", "Partner": "s", "Her partner": "s", "His partner": "s",
           "His son": "c", "Her son": "c", "His daughter": "c", "Her daughter": "c", "Daughter": "c"}
def rels_of(p):
    v = p.get("rel")
    if isinstance(v, list): return v
    if isinstance(v, str) and v.strip():
        try: return json.loads(v.replace("'", '"'))
        except Exception: return []
    return []
def surname_of(p):
    if p.get("last"): return p["last"]
    bare = re.sub(r"\([^)]*\)", " ", p.get("name") or "").split()
    return bare[-1] if bare else ""
def clean_given(s): return re.sub(r"\s+", " ", re.sub(r"\s*,\s*", " ", str(s or ""))).strip(" ,")
def gedname(s): return re.sub(r"\s+", " ", str(s or "").replace("/", " ")).strip()
def has_death(p):
    return p.get("dy") is not None or any(f.get("ty") == "DEAT" and f.get("date") for f in p.get("facts") or [])
def violent_no_year(p):
    """Murdered or deported and the register gives no year of death: the converter's +75 years would carry them decades past it, so they are not drawn."""
    return p.get("dy") is None and bool(re.search(r"murder|deport|camp|auschwitz|theresienstadt|kulmhof", (p.get("died") or "") + " " + " ".join(f.get("place") or "" for f in p.get("facts") or []), re.I))

def not_a_place():
    """Strings data/era/ground.tsv marks «not a place: a sentence or a description the source tree put in the place field»: never offered as a place."""
    out = set()
    for line in io.open(os.path.join(ERA, "ground.tsv"), encoding="utf-8"):
        c = line.rstrip("\n").split("\t")
        if len(c) > 2 and c[2].startswith("not a place"): out.add(c[0])
    return out
NOT_A_PLACE = not_a_place()
okplace = lambda s: s if s and s not in NOT_A_PLACE else None

def register_selection(reg):
    """Returns (drawn dict id -> person, counts). Nobody living, named-only, placeholder, or not clearly dead is drawn."""
    drawn, c, pending = {}, collections.Counter(), set()
    for p in reg["people"]:
        if p.get("living") or p.get("bare"): c["living or named-only (omitted)"] += 1; continue
        if p.get("placeholder"): c["placeholder (a record that stands for nobody)"] += 1; continue
        by = p.get("by")
        documented = p.get("dy") is not None
        long_dead = (not p.get("no_death_recorded")) and by is not None and by <= LONG_DEAD
        if not (documented or long_dead):
            c["no death recorded and not long dead (omitted, not named)"] += 1; continue
        if by is None and p.get("dy") is None: c["no birth year and no death year"] += 1; continue
        if violent_no_year(p): c["murdered or deported, no year of death recorded (not drawn: a year would be invented)"] += 1; continue
        drawn[str(p["id"])] = p
        if not documented: pending.add(str(p["id"]))
    # A person with no death date, held only by "the tree marks them deceased and they were born in 1900 or earlier", is drawn only if they are
    # related to someone else who is drawn. A surname-index entry with no relation and no death date (the archive's own "unproven" Luwinskis) is not.
    keep = set(drawn) - pending
    changed = True
    while changed:
        changed = False
        for i in sorted(pending - keep):
            if any(str(r.get("id")) in keep and RELBAND.get(str(r.get("rel"))) for r in rels_of(drawn[i])): keep.add(i); changed = True
        for i in sorted(pending - keep):   # the relation may be written only on the other person's side
            if any(i in {str(r.get("id")) for r in rels_of(drawn[k]) if RELBAND.get(str(r.get("rel")))} for k in keep if k in drawn): keep.add(i); changed = True
    for i in sorted(pending - keep):
        c["no death date, no relative drawn (surname-index entry, not drawn)"] += 1; del drawn[i]
    return drawn, c

def english_years(p):
    """(birth year, birth approximate, death year, death approximate) from the line's own `dates`, `born` and `died` strings. A death year is None only when the record
    gives none (the converter then estimates one and marks it `dye`); a year that is given but is not exact is approximate (`dya`)."""
    d, born, died = (p.get("dates") or "").strip(), p.get("born") or "", p.get("died") or ""
    by = bya = dy = dya = None
    m = re.match(r"^(?:b\. )?(c\.? ?)?(\d{4})(?:\s*[–-]\s*(c\.? ?)?(\d{4}))?(.*)$", d)
    if m:
        by, bya = int(m.group(2)), bool(m.group(1))
        if m.group(4): dy, dya = int(m.group(4)), bool(m.group(3)) or "probably" in (m.group(5) or "")
    if by is not None and re.search(r"baptis|bapt|\bc\.\s*\d|\babout\b|\bcirca\b|\?", born, re.I): bya = True
    if dy is None and not re.match(r"(not |after|between)", died, re.I):
        m = re.match(r"^(?:\d{1,2} \w+ |Q\d )?(\d{4})\b", died)
        if m: dy, dya = int(m.group(1)), False
    # «..., buried at Aldenham» dates the burial; «(probably)» doubts it; EN_DEATH_YEAR_UNSURE is what the line says elsewhere on the page
    if dy is not None and (re.search(r"\bburied\b|\bburial\b|probably|\bbetween\b|\bc\.", died, re.I) or p.get("slug") in EN_DEATH_YEAR_UNSURE): dya = True
    return by, bool(bya), dy, bool(dya)

# the line's own gap says the year cannot be settled: «the Q3 1863 entry, which cannot be separated from the 1865 one on the index alone»
EN_DEATH_YEAR_UNSURE = {"martha-giddings"}

# the English line's places, (born, died), as the line's own born / died text gives them (the strings the place rules below resolve); None = the line names no single place.
# A death place is NOT given here where the line's only place is a burial (william-hawkins, mary-appleyard, robert-larkin, mary-burch: «buried at Aldenham»; william-field-1802:
# «A William Field of Weston is buried»), a registration the line words as one (caroline-wallis: «registered at Hitchin») or a place the line says it does not know
# (george-william-castle-1862: «the place and cause are not known»).
EN_PLACES = {
 "henry-robert-wear": ("Bermondsey", "Johannesburg"), "martha-maud-castle": ("Baldock", "Johannesburg"),
 "robert-wear": ("Bermondsey", "Southwark"), "emma-hawkins-1859": ("Aldenham", "Hitchin"),
 "george-william-castle-1862": ("Hitchin", None), "caroline-wallis": ("Weston, Hertfordshire", None),
 "joseph-wallis-1827": ("Weston, Hertfordshire", "Hitchin"), "sarah-field-1829": ("Weston, Hertfordshire", "Hitchin"),
 "william-wallis-1807": ("Weston, Hertfordshire", None), "mary-foster-1806": ("Wallington, Hertfordshire", None),
 "william-field-1802": ("Weston, Hertfordshire", None), "elizabeth-phillips-1798": ("Weston, Hertfordshire", None),
 "william-wear": (None, None), "sarah-bloom": (None, None), "john-hawkins-1819": ("Aldenham", None), "emma-larkin-1822": ("Aldenham", None),
 "george-castle-1840": ("Baldock", "Hitchin"), "martha-giddings": ("Baldock", "Hitchin"), "james-giddins": ("Baldock", None),
 "elizabeth-giddins": (None, None), "john-wear": (None, None), "elizabeth-wear": (None, None),
 "william-hawkins": (None, None), "mary-appleyard": (None, None), "robert-larkin": (None, None), "mary-burch": (None, None),
}
EN_SEX = lambda rel: "F" if re.search(r"mother$", rel or "") else ("M" if re.search(r"father$", rel or "") else "U")   # the line's own word for the person (grandfather, great-grandmother); never read off a given name

# ---------------------------------------------------------------- people -> a small GEDCOM
def register_bya(p):
    return p.get("by") is not None and (p.get("byq") is not None or approx(p.get("born")))      # byq: tools/build-register.py's qualifier()
def no_year_of_death(p):
    """`dy` is not a year of death at all (`dye`): the death is not documented (a deportation year stands in), or the record gives only a year the person died AFTER."""
    return p.get("dy") is not None and bool(NOT_DOCUMENTED.search(p.get("died") or "") or p.get("dyq") == "after")
def register_dya(p):
    return p.get("dy") is not None and not no_year_of_death(p) and (p.get("dyq") is not None or approx(p.get("died")))

def build_people(reg, eng):
    """-> list of dict(id, name, given, sur, sex, by, dy, bya, dya, noyear, nodeath, bp, dp, resi[], slug, src, p) and relations (parents, spouses)."""
    drawn, counts = register_selection(reg)
    pe = []
    for rid, p in drawn.items():
        facts = p.get("facts") or []
        def place(ty):
            f = next((f for f in facts if f.get("ty") == ty and okplace(f.get("place"))), None); return f["place"] if f else None
        resi = []
        for f in facts:
            if okplace(f.get("place")) and (f.get("ty") in ("RESI", "CENS", "IMMI", "EMIG") or re.match(r"(Residence|Immigration|Emigration|Census)", f.get("t") or "")):
                yy = re.search(r"(1[5-9]\d\d|20[0-2]\d)", f.get("date") or "")
                resi.append((("ABT " if approx(re.sub(r"^(From|To) ", "", f.get("date") or "")) else "") + yy.group(1) if yy else "", f["place"]))
        died = p.get("died") or ""
        nodeath = bool(NOT_DOCUMENTED.search(died))
        dplace = place("DEAT")                                        # the death event only: a burial place is not a place of death, and neither is a residence
        if rid in DEATH_PLACE_AS_CORRECTED:
            dplace = DEATH_PLACE_AS_CORRECTED[rid]
            if dplace not in died: sys.exit("DEATH_PLACE_AS_CORRECTED: the register's died text for %s no longer says %r; decide the place again" % (rid, dplace))
        if nodeath: dplace = None                                     # the archive says the death is not documented: no death place is claimed
        given = clean_given(p.get("first")) or clean_given(re.sub(r"\([^)]*\)", " ", p["name"]).rsplit(" ", 1)[0])
        pe.append(dict(id=rid, name=p["name"], given=given, sur=surname_of(p), sex=p.get("sex") if p.get("sex") in ("M", "F") else "U",
                       by=p.get("by"), dy=p.get("dy"), bya=register_bya(p), dya=register_dya(p), noyear=no_year_of_death(p), nodeath=nodeath,
                       bp=place("BIRT"), dp=dplace, resi=resi, slug=p["slug"], src="register", p=p))
    eng_ids = {}
    for p in eng["people"]:
        by, bya, dy, dya = english_years(p)
        bpl, dpl = EN_PLACES.get(p["slug"], (None, None))
        parts = p["name"].split()
        pe.append(dict(id="E-" + p["slug"], name=p["name"], given=" ".join(parts[:-1]), sur=parts[-1], sex=EN_SEX(p.get("rel")), by=by, dy=dy,
                       bya=bya, dya=dya, noyear=False, nodeath=False, bp=bpl, dp=dpl, resi=[], slug=p["slug"], src="english", p=p))
        eng_ids[p["slug"]] = "E-" + p["slug"]
    by_id = {x["id"]: x for x in pe}
    slug_id = {x["slug"]: x["id"] for x in pe}
    parents = collections.defaultdict(dict)   # child -> {"F": id, "M": id}
    spouses = set()
    notes = collections.Counter()
    def add_parent(child, par):
        sx = by_id[par]["sex"]
        if sx not in ("M", "F"): notes["parent of unrecorded sex (left out of the family link)"] += 1; return
        k = "F" if sx == "M" else "M"
        if k in parents[child] and parents[child][k] != par: notes["second %s for one child (first kept)" % ("father" if k == "F" else "mother")] += 1; return
        parents[child][k] = par
    for x in pe:
        if x["src"] == "register":
            for r in rels_of(x["p"]):
                oid, band = str(r.get("id")), RELBAND.get(str(r.get("rel")))
                if oid not in by_id or not band: continue
                if band == "p": add_parent(x["id"], oid)
                elif band == "c": add_parent(oid, x["id"])
                else: spouses.add(tuple(sorted((x["id"], oid))))
        else:
            kin = x["p"]["kin"]
            for k in kin.get("parents", []):
                oid = slug_id.get(k.get("s"));
                if oid: add_parent(x["id"], oid)
            for k in kin.get("children", []):
                oid = slug_id.get(k.get("s"))
                if oid: add_parent(oid, x["id"])
            for k in kin.get("spouses", []):
                oid = slug_id.get(k.get("s"))
                if oid: spouses.add(tuple(sorted((x["id"], oid))))
    # the English line names Agnes Kate Castle by her register slug: she is one person (slug_id covers both sources), drawn once
    return pe, parents, spouses, counts, notes

def write_ged(pe, parents, spouses, path):
    by_id = {x["id"]: x for x in pe}
    fams, fam_of_child, fam_of_spouse = {}, {}, collections.defaultdict(list)
    def fam(h, w):
        k = (h, w)
        if k not in fams: fams[k] = "@F%d@" % (len(fams) + 1)
        return fams[k]
    for c, d in sorted(parents.items()):
        fam_of_child[c] = fam(d.get("F"), d.get("M"))
    for a, b in sorted(spouses):
        if by_id[a]["sex"] == "F" and by_id[b]["sex"] != "F": a, b = b, a
        k = fam(a, b)
        for q in (a, b):
            if k not in fam_of_spouse[q]: fam_of_spouse[q].append(k)
    out = ["0 HEAD", "1 CHAR UTF-8"]
    for x in pe:
        out += ["0 @%s@ INDI" % x["id"], "1 NAME %s /%s/" % (gedname(x["given"]), gedname(x["sur"])), "1 SEX %s" % x["sex"]]
        if x["by"] is not None or x["bp"]:
            out.append("1 BIRT")
            if x["by"] is not None: out.append("2 DATE %s%d" % ("ABT " if x["bya"] else "", x["by"]))
            if x["bp"]: out.append("2 PLAC %s" % x["bp"])
        if x["dy"] is not None or x["dp"] or x["src"] == "english":
            out.append("1 DEAT")
            if x["dy"] is not None: out.append("2 DATE %s%d" % ("ABT " if x["dya"] else "", x["dy"]))
            if x["dp"]: out.append("2 PLAC %s" % x["dp"])
        elif x["src"] == "register" and x["by"] is not None and x["by"] <= LONG_DEAD and not x["p"].get("no_death_recorded"):
            out.append("1 DEAT")           # the tree marks them deceased and they were born long ago; no date is invented here
        for yy, pl in x["resi"]:
            out += ["1 RESI"] + (["2 DATE %s" % yy] if yy else []) + ["2 PLAC %s" % pl]
        if x["id"] in fam_of_child: out.append("1 FAMC %s" % fam_of_child[x["id"]])
        for fx in fam_of_spouse.get(x["id"], []): out.append("1 FAMS %s" % fx)
    for (h, w), fx in fams.items():
        out.append("0 %s FAM" % fx)
        if h: out.append("1 HUSB @%s@" % h)
        if w: out.append("1 WIFE @%s@" % w)
        for cid, f in sorted(fam_of_child.items()):
            if f == fx: out.append("1 CHIL @%s@" % cid)
    out.append("0 TRLR")
    io.open(path, "w", encoding="utf-8").write("\n".join(out) + "\n")

# ---------------------------------------------------------------- places
class Atlas:
    def __init__(self, path):
        sys.path.insert(0, os.path.join(path, "scripts")); import geo
        self.geo = geo
        self.countries = jl(os.path.join(path, "data", "countries.json"))["countries"]
        self.places = jl(os.path.join(path, "data", "places.json"))["places"]
        self.by_id = {x["id"]: x for x in self.places}
        self.byname = collections.defaultdict(list)
        for x in self.places:
            for nm in [x["name"]] + [n["n"].split(",")[0] for n in x.get("names", [])]: self.byname[fold(nm)].append(x)
        self.gz_path = os.path.join(path, "data", "gazetteer.json.gz"); self._gz = None
    @property
    def gaz(self):
        if self._gz is None:
            self._gz = collections.defaultdict(list)
            for x in json.load(gzip.open(self.gz_path))["places"]:
                self._gz[fold(x["n"])].append(x)
        return self._gz
    def entry(self, name, lat, lon, how, shown=None):
        iso = self.geo.country_of(lat, lon)
        if not iso: return None
        hit = next((x for x in self.byname.get(fold(name), []) if x.get("country") == iso and km(lat, lon, x["lat"], x["lon"]) <= 15), None)
        return {"name": shown or name, "lat": lat, "lon": lon, "country": self.countries.get(iso, {}).get("name", iso), "iso": iso,
                "atlas_id": hit["id"] if hit else None, "how": how}
    def gazetteer(self, name, iso, near=None, pop_min=None, ):
        c = [x for x in self.gaz.get(fold(name), []) if x["k"] == iso]
        if near: c = [x for x in c if km(near[0], near[1], x["y"], x["x"]) <= near[2]]
        if pop_min is not None: c = [x for x in c if (x.get("p") or 0) >= pop_min]
        return c

def read_tsv(path):
    rows = []
    for line in io.open(path, encoding="utf-8"):
        if line.startswith("#") or not line.strip(): continue
        rows.append(line.rstrip("\n").split("\t"))
    return rows

def same_place(first, town):
    f, t = fold(first), fold(town)
    return f == t or f.startswith(t + " ") or t.startswith(f + " ")
ALIAS_TOWN = {"posen": "poznan", "schubin": "szubin", "frankfurt am main": "frankfurt", "brisbane": "brisbane", "porto": "porto"}
INTOWN = re.compile(r"cemetery|friedhof|kadisha|westpark|west park|\bst\.? ", re.I)

def seed_place_map(atlas, used, report):
    """Fill place_map.json for every place string in `used` that rules 1-3 settle; the converter takes the rest (rule 4)."""
    adds = jl(os.path.join(OUT, "place-additions.json"))
    towns = {r[0]: (float(r[1]), float(r[2]), r[3] if len(r) > 3 else "") for r in read_tsv(os.path.join(ERA, "towns.tsv")) if r[0] != "town"}
    ground = {r[0]: r for r in read_tsv(os.path.join(ERA, "ground.tsv")) if r[0] != "place"}
    pm, how = {}, collections.Counter()
    def directive(d, raw):
        if "atlas_id" in d:
            x = atlas.by_id[d["atlas_id"]]; e = atlas.entry(x["name"], x["lat"], x["lon"], "Record Atlas place %s; %s" % (x["id"], d["why"]))
            if e: e["atlas_id"] = x["id"]
            return e
        if "gazetteer" in d:
            nm, iso = d["gazetteer"][:2]
            c = atlas.gazetteer(nm, iso, near=d.get("near"), pop_min=d.get("pop_min"))
            if len(c) != 1: sys.exit("place-additions: %r gives %d gazetteer matches for %r (need exactly one): %s" % (nm, len(c), raw, [(x['y'], x['x'], x.get('p')) for x in c][:5]))
            x = c[0]; return atlas.entry(d.get("shown") or nm, x["y"], x["x"], "Record Atlas GeoNames gazetteer, the one %s in %s%s; %s" % (nm, iso, " within %s" % d["near"][2:] if d.get("near") else (" of %d+ people" % d["pop_min"] if d.get("pop_min") else ""), d["why"]))
        return atlas.entry(d["name"], d["lat"], d["lon"], d["why"])
    for raw in sorted(used):
        if raw in adds["places"]:
            e = directive(adds["places"][raw], raw)
            if e: pm[raw] = e; how["place-additions.json (this string)"] += 1
            continue
        g = ground.get(raw)
        if g and len(g) > 3 and g[3] and g[3] in towns:
            lat, lon, th = towns[g[3]]; tname = g[3]
            first = re.split(r"[,/|(]", raw)[0].strip()
            direct = same_place(first, tname) or ALIAS_TOWN.get(fold(first)) == fold(tname) or bool(INTOWN.search(first)) or fold(first) == fold(tname)
            how_ = "data/era/ground.tsv names the town %s; point from data/era/towns.tsv (%s); country by the Atlas's geo.country_of" % (tname, th)
            if direct:
                e = atlas.entry(tname, lat, lon, how_)
                how["ground.tsv + towns.tsv (the town itself)"] += 1
            else:
                c = atlas.gazetteer(first, atlas.geo.country_of(lat, lon) or "", near=(lat, lon, 40)) if first else []
                if len(c) == 1:
                    e = atlas.entry(first, c[0]["y"], c[0]["x"], "the Atlas GeoNames gazetteer has one %s in the country within 40 km of %s, the archive's point (data/era/ground.tsv names the district)" % (first, tname))
                    how["ground.tsv district + the one GeoNames village within 40 km"] += 1
                else:
                    e = atlas.entry(tname, lat, lon, how_ + "; the village %s is not found once in the gazetteer within 40 km, so it is drawn at the town and named 'near'" % first, shown="%s (near %s)" % (first, tname))
                    report["district_level"].append(raw); how["ground.tsv + towns.tsv, drawn 'near' the town"] += 1
            if e: pm[raw] = e
            continue
        if g and len(g) > 2:
            tn = g[2].split(":")[0].strip()
            d = adds["by_ground_town"].get(tn)
            if d and raw not in adds.get("exclude", {}):
                e = directive(d, raw)
                if e: pm[raw] = e; how["place-additions.json (by the town ground.tsv names)"] += 1
    return pm, how

def collect_places(ged):
    out = collections.Counter()
    for line in io.open(ged, encoding="utf-8"):
        m = re.match(r"^\d PLAC (.*)$", line.rstrip("\n"))
        if m: out[m.group(1).strip()] += 1
    return out

def build(a):
    os.makedirs(OUT, exist_ok=True)
    reg, eng, fams = jl(os.path.join(DATA, "register.json")), jl(os.path.join(DATA, "english-people.json")), jl(os.path.join(DATA, "families.json"))
    pe, parents, spouses, counts, notes = build_people(reg, eng)
    ged = os.path.join(OUT, "people.ged"); write_ged(pe, parents, spouses, ged)
    slugs = {x["id"]: x["slug"] for x in pe}
    io.open(os.path.join(OUT, "slugs.json"), "w", encoding="utf-8").write(json.dumps(slugs, ensure_ascii=False))
    atlas_dir = atlas_path(); atlas = Atlas(atlas_dir)
    report = {"district_level": []}
    used = collect_places(ged)
    pm, how = seed_place_map(atlas, used, report)
    pm_path = os.path.join(OUT, "place_map.json")
    io.open(pm_path, "w", encoding="utf-8").write(json.dumps(pm, indent=1, ensure_ascii=False))
    print("place_map: %d of %d place strings settled before the converter (%s)" % (len(pm), len(used), dict(how)))
    # colour: the archive's own declared family
    famlist = fams["families"]
    fam_of_surname = {}
    for f in famlist:
        for s in list(f.get("register") or []) + list(f.get("english") or []): fam_of_surname[fold(s)] = f
    fam_of_id = {str(i): f for f in famlist for i in (f.get("register_ids") or [])}
    def family(x):
        f = fam_of_id.get(x["id"]) or fam_of_surname.get(fold(x["sur"]))
        return f["slug"] if f else None
    fam_label = {f["slug"]: f["name"] for f in famlist}
    cnt = collections.Counter(family(x) for x in pe if family(x))
    top = [s for s, _ in cnt.most_common(7)]
    tree = os.path.join(OUT, "tree.json")
    cmd = [sys.executable, os.path.join(TP, "gedcom_to_tree.py"), ged, "--out", tree, "--place-map", pm_path, "--atlas", atlas_dir, "--living", "omit",
           "--lines", "8", "--focus", "9500001", "--slugs", os.path.join(OUT, "slugs.json"), "--title", "Roots & Routes",
           "--subtitle", "Explore the family tree ten ways: by generation, place, era and relationship. Click anyone and every view follows."]
    if a.accept_unique: cmd.append("--accept-unique")
    run(cmd)
    t = jl(tree)
    fam_by_pid = {x["id"]: family(x) for x in pe}
    names = {x["id"]: (x["given"], x["sur"]) for x in pe}
    for p in t["people"]: p["given"], p["sur"] = names[p["id"]]
    key_i = {s: i for i, s in enumerate(top)}
    for p in t["people"]:
        p["line"] = key_i.get(fam_by_pid.get(p["id"]), 7)
        p["page"] = "/people/%s/" % slugs[p["id"]] if p["id"] in slugs else None
        if p["page"] is None: p.pop("page")
    t["lines"] = [{"sur": fam_label[s], "host": HOST} for s in top] + [{"sur": "Other", "host": HOST}]
    t["meta"].update({"rowLabel": "Family line", "lineLabel": "Family line"})
    drop_conflicts(t, tree)
    mark_unrecorded_deaths(t, pe)
    add_full_dates(t, pe)
    add_correction_counts(t, pe)
    canvas = add_everyone_else(t, reg)
    io.open(tree, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, separators=(",", ":")))
    rep_path = os.path.splitext(tree)[0] + ".report.json"; rep = jl(rep_path)
    drawn_reg = sum(1 for p in t["people"] if not p["id"].startswith("E-")); drawn_en = len(t["people"]) - drawn_reg
    unresolved = rep.get("unresolved_places") or {}
    rep["adapter"] = {
        "register_people_published": len(reg["people"]), "register_not_offered_to_the_converter": dict(counts),
        "english_line_people_offered": len(eng["people"]), "english_line_relatives_not_drawn": "79 relatives named without a page of their own (no sex, no place, mostly no death)",
        "offered_to_the_converter": len(pe), "drawn": len(t["people"]), "drawn_register": drawn_reg, "drawn_english_line": drawn_en,
        "for_the_canvas": canvas, "family_link_notes": dict(notes), "place_strings_used": len(used), "place_strings_settled_before_converter": len(pm), "how_placed": dict(how),
        "district_level_place_strings": report["district_level"], "unresolved_place_strings": unresolved,
    }
    io.open(rep_path, "w", encoding="utf-8").write(json.dumps(rep, indent=1, ensure_ascii=False))

def drop_conflicts(t, tree):
    """A person whose recorded death comes before their birth, or more than 110 years after it, is not one life: not drawn, counted in tree.report.json,
    every relation to them removed."""
    bad = {p["id"] for p in t["people"] if p.get("dy") is not None and not 0 <= p["dy"] - p["by"] <= 110}
    rep_path = os.path.splitext(tree)[0] + ".report.json"; rep = jl(rep_path)
    rep["conflicts"] = [{"id": p["id"], "slug": p.get("slug"), "born": p["by"], "died": p["dy"]} for p in t["people"] if p["id"] in bad]
    io.open(rep_path, "w", encoding="utf-8").write(json.dumps(rep, indent=1, ensure_ascii=False))
    if not bad: return
    t["people"] = [p for p in t["people"] if p["id"] not in bad]
    for p in t["people"]:
        for k in ("father", "mother"):
            if p.get(k) in bad: p[k] = None
        p["spouse"] = [x for x in p["spouse"] if x not in bad]; p["kids"] = [x for x in p["kids"] if x not in bad]
    if t.get("focus") in bad: t["focus"] = t["people"][0]["id"]
    print("conflicts: %d people whose death is before their birth, or over 110 years later, are not drawn" % len(bad))

def mark_unrecorded_deaths(t, pe):
    """Where `dy` is no year of death (no_year_of_death), `dye`, never `dya`. Where the register says the death is not documented the converter has already drawn no
    place of death (`dpu`); the person's last recorded residence is carried as the last stop of a route (two stops, no arrival year, which the viewer calls no place of
    death), unless the converter drew a route from a dated residence. Nothing else is changed after conversion: `dp`, `dpu`, `dpt` and `bye` / `dya` are the converter's."""
    by = {x["id"]: x for x in pe}; pm = jl(os.path.join(OUT, "place_map.json")); n = r = 0
    for p in t["people"]:
        x = by.get(p["id"])
        if not x: continue
        if x["noyear"]: p["dye"] = True; p.pop("dya", None); n += 1
        if not x["nodeath"]: continue
        last = (pm.get(x["resi"][-1][1]) or {}).get("name") if x["resi"] else None
        if p.get("dpu") and not p.get("route") and last and last != p["bp"]: p["route"] = [[p["bp"], None, 0], [last, None, 0]]; r += 1
    print("unrecorded deaths: %d years marked as no year of death, %d last residences carried as the last stop" % (n, r))

def add_full_dates(t, pe):
    """Optional per-person `bd` / `dd` in tree.json (16 November 2026, as TheLerena 78a663b9): the person's own `born` / `died` string, byte for byte, which is what the
    person page prints, and ONLY where it is a full date (see full_date). `t["people"]` holds only the people drawable() let through (never living, never named-only, never a
    placeholder) and not the conflicts, so a living person never carries one. `by` / `dy` and `bye` / `dya` / `dye` still carry the year and its approximation."""
    by = {x["id"]: x for x in pe}; nb = nd = 0
    for p in t["people"]:
        src = (by.get(p["id"]) or {}).get("p") or {}
        if full_date(src.get("born")): p["bd"] = src["born"]; nb += 1
        if full_date(src.get("died")): p["dd"] = src["died"]; nd += 1
    print("full dates: %d births, %d deaths" % (nb, nd))

def add_correction_counts(t, pe):
    """Optional per-person `cx` in tree.json (16 November 2026): the NUMBER of corrections this archive has recorded about that person, an integer >= 1, absent when there are none.
    A count only, never what a correction says. It is exactly the list the person page prints under "Corrected": register.json's own `corrections` on that person's record
    (tools/build-register.py attaches a correction to a person by the person's id, whole id, no name matching), so the number agrees with the page by construction. A
    correction whose id is no person's (a note that is not about one register person) is on /corrections/ and counted for nobody. `t["people"]` holds only the people the page
    draws (never living, named-only or placeholder), so a living person never carries one. The English line has no corrections."""
    by = {x["id"]: x for x in pe}; n = 0
    for p in t["people"]:
        x = by.get(p["id"])
        k = len((x["p"].get("corrections") or [])) if x and x["src"] == "register" else 0
        if k >= 1: p["cx"] = k; n += 1
    print("corrections: %d people carry cx" % n)

def add_everyone_else(t, reg):
    """Every register person who is not on the maps, for the Record Atlas Tree Canvas (17 November 2026, David: «if it's in the archive it must be shown in the canvas»).
    The maps (this page's own views) draw only people with a place and a year; the canvas needs neither, so the rest are sent as `t["undrawn"]`, which this page's views and
    checker ignore. Two shapes:
      the dead people the maps skip (a surname-index entry, an undated or unplaced death, a death with no year) and the placeholders (records that stand for nobody: an unnamed
      spouse or parent the source tree held a slot for; `ph: true` marks them):
          {id, sex, given, sur, by, dy, bye, dya, dye, father, mother, spouse, kids}, no place, no page (the flags as for a drawn person)
      the living and named-only (the register's `living` / `bare`) and the people with no death recorded who are not long dead (David's yes, 17 November 2026):
          {id, sex, given, sur, father, mother, spouse, kids, living: true}: NAME AND FAMILY ONLY, which is what their own pages print, with no date, place or page. A named-only person
          (the subject) carries his parents only, as his page does.
    Links go only to people that are themselves in the tree or the undrawn, so nothing points at someone left out."""
    LD = LONG_DEAD
    drawn = {p["id"] for p in t["people"]}
    kind = {}      # id -> "dead" | "placeholder" | "living" | "bare" | "unproven" (no death recorded, not long dead)
    for p in reg["people"]:
        i = str(p["id"])
        if i in drawn: continue
        if p.get("bare"): kind[i] = "bare"
        elif p.get("living"): kind[i] = "living"
        elif p.get("placeholder"): kind[i] = "placeholder"
        else:
            documented = p.get("dy") is not None
            long_dead = (not p.get("no_death_recorded")) and p.get("by") is not None and p["by"] <= LD
            kind[i] = "dead" if (documented or long_dead) else "unproven"
    by_id = {str(p["id"]): p for p in reg["people"]}
    here = drawn | set(kind)
    par, spo, kid = collections.defaultdict(dict), collections.defaultdict(set), collections.defaultdict(set)
    def add_parent(child, parent):
        sx = (by_id.get(parent) or {}).get("sex")
        if sx in ("M", "F"): par[child].setdefault("father" if sx == "M" else "mother", parent)
        kid[parent].add(child)
    for p in reg["people"]:
        x = str(p["id"])
        for r in rels_of(p):
            o, band = str(r.get("id")), RELBAND.get(str(r.get("rel")))
            if o not in by_id or not band: continue
            if band == "p": add_parent(x, o)
            elif band == "c": add_parent(o, x)
            else: spo[x].add(o); spo[o].add(x)
    def links(i, parents_only=False):
        return {"father": par[i].get("father") if par[i].get("father") in here else None,
                "mother": par[i].get("mother") if par[i].get("mother") in here else None,
                "spouse": [] if parents_only else sorted(o for o in spo[i] if o in here), "kids": [] if parents_only else sorted(o for o in kid[i] if o in here)}
    def names(p):
        if p.get("placeholder") and re.match(r"Unknown\b", p["name"]): return "Unknown", p["name"][len("Unknown"):].strip()   # «Unknown de Witt»: the given name is the word Unknown, the surname is what follows
        given = clean_given(p.get("first")) or clean_given(re.sub(r"\([^)]*\)", " ", p["name"]).rsplit(" ", 1)[0])
        return given, surname_of(p)
    undrawn = []
    for i, k in kind.items():
        p = by_id[i]; given, sur = names(p); sex = {"M": "m", "F": "f"}.get(p.get("sex"), "u")
        if k in ("living", "bare", "unproven"):
            row = dict(id=i, sex=sex, given=given, sur=sur); row.update(links(i, k == "bare")); row["living"] = True
        else:
            row = dict(id=i, sex=sex, given=given, sur=sur, by=p.get("by"), dy=p.get("dy"))
            if register_bya(p): row["bye"] = True
            if register_dya(p): row["dya"] = True
            if no_year_of_death(p): row["dye"] = True
            row.update(links(i))
            if k == "placeholder": row["ph"] = True
        undrawn.append(row)
    t["undrawn"] = undrawn
    n = collections.Counter(kind.values())
    print("undrawn for the canvas: %d dead, %d placeholders, %d living or named-only, %d no death recorded (name and family only)" % (n["dead"], n["placeholder"], n["living"] + n["bare"], n["unproven"]))
    return {"undrawn_dead": n["dead"], "undrawn_placeholders": n["placeholder"], "name_and_family_only_living": n["living"] + n["bare"], "name_and_family_only_no_death_recorded": n["unproven"]}

def write_roots_links(tree):
    ids = sorted(p["id"] for p in jl(tree)["people"])
    out = {"note": "The people Roots & Routes draws, by person id. Made by tools/build-tree-page.py; do not edit by hand.", "people": ids}
    io.open(os.path.join(ROOT, "site", "public", "roots-links.json"), "w", encoding="utf-8").write(json.dumps(out, ensure_ascii=False, separators=(",", ":")))
    print("roots-links: %d people" % len(ids))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true"); ap.add_argument("--accept-unique", action="store_true")
    a = ap.parse_args()
    if a.check:
        try: have = jl(os.path.join(OUT, "tree.json"))["meta"]["inputs"]
        except Exception: print("tree page: not built yet. python3 tools/build-tree-page.py"); sys.exit(1)
        if have != inputs_hash(): print("tree page is STALE: the register, the English line, the families, the place files or the builder changed since it was built.\n  python3 tools/build-tree-page.py --accept-unique"); sys.exit(1)
        print("tree page is current"); return
    build(a)
    tree = os.path.join(OUT, "tree.json"); pm = os.path.join(OUT, "place_map.json"); ad = os.path.join(OUT, "atlas-data.json"); page = os.path.join(OUT, "roots.html")
    run([sys.executable, os.path.join(TP, "build_atlas_data.py"), "--atlas", atlas_path(), "--tree", tree, "--place-map", pm, "--out", ad])
    t = jl(tree); t["meta"]["inputs"] = inputs_hash()
    io.open(tree, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, separators=(",", ":")))
    write_roots_links(tree)
    tpl = os.path.join(TP, "tree-views.template.html")
    run([sys.executable, os.path.join(TP, "build_page.py"), "--template", tpl, "--tree", tree, "--atlas-data", ad, "--out", page, "--ext", EXT])
    run([sys.executable, os.path.join(TP, "check_tree_page.py"), "--tree", tree, "--atlas-data", ad, "--page", page])

if __name__ == "__main__": main()
