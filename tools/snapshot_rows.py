#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Which of the pictures this archive already publishes are record pages, for /snapshots/ (29 November 2026).

    python3 ../tools/snapshot_rows.py            # from site/: writes site/src/data/snapshot-rows.json
    python3 ../tools/snapshot_rows.py --check    # fails if the committed file is stale or a rule is broken

The kit's tools/snapshots.py reads that file (sources/snapshots.config.json, `extra`) with sources/snapshots.psv,
checks every row and writes site/src/data/snapshots.json.

THE RULE. A row is a picture of a record page, or of one entry on it, that a page of this site already shows: a
register entry, an index leaf, a printed list, an official document. Not a painting, a web printout, a book cover
or a portrait. Nothing that names a person who is living or may be. A NEW FIND GOES IN sources/snapshots.psv, not
here; this table is the pictures the site already showed on the day the page was made.

NOTHING IS TRANSCRIBED ANEW. `title`, `film`, `where` and `says` come from the captions on /leibholz/, /kurt/ and
/dna/, from data/record-plates.json (a plate's label is its title) and from the source lines of the ledger files in
data/. No image is copied: each row points at the file where it already is.

WHO A PICTURE SUPPORTS is read from the archive's own data, never matched by name:
    ("death", "<register entry>")  the person in register.json whose Death fact cites that register entry
    ("subject", "<page>")          the person site/src/data/page-subjects.json says that page is about
    ("story", "<evidence words>")  the people linked in the story.json paragraph that cites that record
    ("married", "<date>", "<place>")  the people whose Marriage fact in register.json is that day at that place
A tie that finds nobody fails, so it cannot lapse quietly. A row with no tie supports no named person.

Every picture data/record-plates.json says may be shown must be a row (here or in the .psv) or be left out below
with a reason, so a new plate gets a decision.
"""
import argparse
import io
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "src" / "data"
PUBLIC = ROOT / "site" / "public"
OUT = DATA / "snapshot-rows.json"

SZUBIN_M = "Archiwum Państwowe w Bydgoszczy, USC Szubin Miasto, sygn. 141: marriage register 1874"
SZUBIN_D = "Archiwum Państwowe w Bydgoszczy, USC Szubin Miasto, sygn. 246: alphabetical index to the Schubin death register, 1894 to 1908"
ADRESSBUCH = "Berliner Adressbuch 1913 (Zentral- und Landesbibliothek Berlin)"
BIRTHS = "Landesarchiv Berlin, P Rep. 523 Nr. 1395: name index to the birth register, Standesamt Berlin VIII, 1912"
MARR_INDEX = "Landesarchiv Berlin, P Rep. 161 Nr. 271: name index to the marriage register, Standesamt Schöneberg II, 1924 to 1928"
MARR = "Landesarchiv Berlin, P Rep. 161 Nr. 171: Standesamt Schöneberg II, marriage register 1924"
WEDDING = "Landesarchiv Berlin, P Rep. 830 Nr. 114: Standesamt Berlin-Wedding, death register 1943"
DEATHS = "Landesarchiv Berlin: name indexes to the Berlin death registers, borough by borough"
GAZETTE = "Reichsgesetzblatt 1938, Teil I"
PAPERS = "Family papers in the family's keeping: Kurt Luwinski's driving licence and driving permit of 1934 and passport of 1939"
ROSEBANK = "Original Marriage Register, Rosebank, Johannesburg (supplied by the Church of the Immaculate Conception, Rosebank)"

KURT = ("subject", "kurt")
WEDDING_1924 = ("married", "Jan 5 1924", "Schöneberg")


def row(rid, file, title, film, where, says, tie=None, view=""):
    return {"id": rid, "file": file, "title": title, "film": film, "where": where, "says": says, "tie": tie, "view": view}


ROWS = [
    # Schubin, 1874: the entry line the reading rests on, and the controls it was read against
    row("szubin-1874-akt9-parents", "pollnow-1874-marriage.jpg",
        "Standesamt Schubin, marriage entry akt 9 of 1874, the line naming the groom's parents", SZUBIN_M,
        "akt nr 9 of 1874, scan 10",
        "“…holz und der [name] geb. Pollnow”. The disputed capital of the mother's forename and the clerk's certain P of Pollnow are on this one line.",
        ("story", "akt nr 9")),
    row("szubin-1874-control-h", "pollnow-1874-control-H.jpg",
        "The registrar's capital H, in the word Hammerstein", SZUBIN_M,
        "akt nr 9 of 1874, scan 10",
        "H, from Hammerstein, written twice on this page as the groom's birthplace and residence, so the reading is certain."),
    row("szubin-1874-control-p", "pollnow-1874-control-P.jpg",
        "The registrar's capital P, in the word Pollnow", SZUBIN_M,
        "akt nr 9 of 1874, scan 10",
        "P, from Pollnow, four words along the same line as the name in question."),
    row("szubin-1874-control-w", "pollnow-1874-control-W.jpg",
        "The registrar's capital W, in the surname Wengatz", SZUBIN_M,
        "akt nr 8 of 1874, the scan before akt nr 9",
        "W, from Wengatz, in the same hand and ink. His W is two rounded, looping arches, with no straight strokes and no crossbar."),
    row("szubin-1874-akt8-december", "akt8-december-1874.jpg",
        "Standesamt Schubin, akt 8 of 1874, the date line used as a control", SZUBIN_M,
        "akt nr 8 of 1874, the date line",
        "“December” on the date line of the previous entry, in the same hand. The word on akt nr 9 has the same construction: one large looped capital D, then “ecember”."),
    # Schubin death index
    row("szubin-death-index-l", "szubin-sterbe-index-L.jpg",
        "The Schubin death index: the head of the L slot", SZUBIN_D,
        "scan 45",
        "Surnames beginning with L, grouped under year headings. K ends on scan 44 and M begins on scan 49; the first name in the slot is Lehmann, Moses, Schneider."),
    # The directories
    row("adressbuch-1913-standesamt-i", "charlottenburg-standesamt-i-1913.png",
        "Berliner Adressbuch 1913, Charlottenburg part, printed page 505: Standesamt I", ADRESSBUCH,
        "Charlottenburg part, printed page 505",
        "“Standesamt I. Rankestr. 10. Umfassend die Stadtbezirke Hochschulviertel 1–7, Am Kurfürstendamm 1–6, Ostviertel 1–8.” Standesbeamter: v. Fischer-Treuenfeld."),
    row("adressbuch-1913-ostviertel", "ostviertel-2-1913.png",
        "The 1913 district list: the streets of Ostviertel 2", ADRESSBUCH,
        "Charlottenburg part, printed page 673, the Stadtteile und Stadtbezirke list",
        "The strip carries “Lutherstr. 12–43” among the streets of Ostviertel 2 (the district heading sits above this crop), and number 34 falls inside that range."),
    row("adressbuch-1913-lutherstrasse-34", "lutherstrasse-34-1913.png",
        "The household at Lutherstraße 34 in 1913", ADRESSBUCH,
        "Teil III, printed page 535",
        "“Leibholz, J., Kfm.” among the tenants of one apartment house, with 35 E. Waldeyer starting the next house below. A surname is not a religion and a shared address is not a relationship."),
    # Berlin: birth, marriage, decree, death
    row("birth-index-1912-nr-963", "kurt-963.png",
        "The 1912 birth index of Standesamt Berlin VIII: Luwinski, Kurt Myszislaus, 963", BIRTHS,
        "page 75, the May block",
        "“Luwinski · Kurt Myszislaus. · 963”, between Lentz (919) and Labardin (965).",
        KURT),
    row("marriage-index-1924-nr-6", "leibholz-luwinski-1924.png",
        "The 1924 marriage index: Leibholz and Luwinski, number 6", MARR_INDEX,
        "page 221, under the year 1924",
        "Leibholz, mos., married to Luwinski, kath., number 6, and the same entry again under Luwinski: the index enters every marriage twice.",
        WEDDING_1924),
    row("marriage-1924-nr-6-sheet-1", "leibholz-luwinski-1924-blatt1.jpg",
        "Standesamt Schöneberg II, marriage register 1924 Nr. 6, first sheet", MARR,
        "Nr. 6, first sheet",
        "The merchant Jakob Leibholz and the milliner Auguste Luwinski, at Berlin-Schöneberg on 5 January 1924. The two blocks in the right margin were added fifteen and sixteen years after the wedding.",
        WEDDING_1924),
    row("marriage-1924-nr-6-sheet-2", "leibholz-luwinski-1924-blatt2.jpg",
        "Standesamt Schöneberg II, marriage register 1924 Nr. 6, second sheet", MARR,
        "Nr. 6, second sheet",
        "The witnesses, the registrar's formula, and four signatures in the parties' own hands.",
        WEDDING_1924),
    row("decree-1938-page-1044", "rgbl-1938-1044.png",
        "The Second Decree on family names and forenames, 17 August 1938", GAZETTE,
        "Nr. 130, page 1044; scan via Wikimedia Commons from the Austrian National Library's digitised run",
        "The Zweite Verordnung zur Durchführung des Gesetzes über die Änderung von Familiennamen und Vornamen. § 2 required Jews with other forenames to add Israel or Sara from 1 January 1939."),
    row("death-1943-wedding-nr-1291", "gertrud-leibholz-sterbeeintrag-1943.jpg",
        "Standesamt Berlin-Wedding, death register 1943 Nr. 1291", WEDDING,
        "Nr. 1291, entered 8 March 1943",
        "Gertrud Sara Leibholz, born 13 July 1894 in Berlin, died 27 February 1943 at Iranische Straße 2, in the Jewish Hospital. The cause of death is written at the foot."),
    # The Berlin death indexes
    row("death-index-kreuzberg-1948-nr-2493", "heinrich-leibholz-kreuzberg-1948.png",
        "Kreuzberg death index 1948: Leibholz, Heinrich, Nr. 2493", DEATHS,
        "Standesamt Kreuzberg 1948, P Rep. 510 Nr. 667, page 180, under August",
        "“Leibholz · Heinrich · 2493 · 9.”, under the month heading August, among neighbouring surnames beginning with L.",
        ("death", "Sterberegister Kreuzberg 1948 Nr. 2493")),
    row("death-index-kreuzberg-1960-nr-316", "klara-leipsholz-kreuzberg-1960.png",
        "Kreuzberg death index 1960: Leipsholz geb. Diedring, Johanne Klara, Nr. 316", DEATHS,
        "Standesamt Kreuzberg 1960, P Rep. 510 Nr. 679, page 123, under Februar",
        "“Leipsholz geb. Diedring · Johanne Klara · 4. · – · 316”. The religion column is a dash; the archive has only the index, not the entry.",
        ("death", "Sterberegister Kreuzberg 1960 Nr. 316")),
    row("death-index-tiergarten-1974-nr-1160", "ella-leibholz-tiergarten-1974.png",
        "Tiergarten death index 1974: Leibholz geb. Baesler, Ella Josephine Martha, Nr. 1160", DEATHS,
        "Standesamt Tiergarten 1974, P Rep. 820 Nr. 37, page 67",
        "“Leibholz geb. Baesler · Ella Josephine Martha · 22.6. · 1160 · ev.”, directly under Leiber verh. Neumann.",
        ("death", "Sterberegister Tiergarten 1974 Nr. 1160")),
    row("death-index-tempelhof-1982-nr-161", "leibholz-tempelhof-1982.png",
        "Tempelhof death index 1982: Leibholz geb. Schötzow, Charlotte Herta Marie, Nr. 161", DEATHS,
        "Standesamt Tempelhof 1982, P Rep. 150 Nr. 943, page 76",
        "“Leibholz geb. Schötzow · Charlotte Herta Marie · 14. 1. · 161 · ev.”, under Lehrke.",
        ("death", "Sterberegister Tempelhof 1982 Nr. 161")),
    row("death-index-wilmersdorf-1983-nr-304", "hilde-leibholz-wilmersdorf-1983.png",
        "Wilmersdorf death index 1983: Leibholz, Hilde Henriette, Nr. 304", DEATHS,
        "Standesamt Wilmersdorf 1983, P Rep. 570 Nr. 2361, page 70",
        "“Leibholz · Hilde Henriette · 7. 2. · 304”, under Lehnig. No married name, and the religion column is left blank.",
        ("death", "Sterberegister Wilmersdorf 1983 Nr. 304")),
    row("death-index-reinickendorf-1988-nr-2306", "leipholz-marie-1988.jpg",
        "Reinickendorf death index 1988: Leipholz, Marie", DEATHS,
        "Standesamt Reinickendorf 1988, P Rep. 130 Nr. 1484, page 76",
        "The picture shows the name on the row, printed between Leinkram and Leisegang. The full row reads “Leipholz | Marie | 05.11. | 2306 | ev.”",
        ("death", "Sterberegister Reinickendorf 1988 Nr. 2306")),
    # Kurt's own papers
    row("licence-1934-cover", "kurt-fuehrerschein-1934-cover.jpg",
        "Kurt's Berlin driving licence of 1934, the cover", PAPERS,
        "driving licence, form Nr. 23 II (Berlin 1933), the cover page",
        "The Führerschein, printed in Fraktur and completed by hand: issued for Kurt Luwinski, born at Berlin on 11 May 1912.",
        KURT),
    row("licence-1934-inner", "kurt-fuehrerschein-1934-inner.jpg",
        "Kurt's Berlin driving licence of 1934, the inside", PAPERS,
        "driving licence, the inner spread, Liste Nr. 9002/34",
        "Dated Berlin, 30 January 1934, under the Police President's stamp, with two 2-Mark Prussian fee stamps and the holder's signature. Verbrennungsmaschinen stands; Elektromotoren and Dampfmaschinen are struck out.",
        KURT),
    row("permit-1934-cover", "kurt-idp-1934-cover.jpg",
        "Kurt's international driving permit of 1934, the cover", PAPERS,
        "international driving permit, the cover",
        "Internationaler Führerschein under the International Convention of 24 April 1926, issued at Berlin on the 26th; the month is a faded rubber stamp and is not read.",
        KURT),
    row("permit-1934-holder-page", "kurt-idp-1934-angaben.jpg",
        "Kurt's international driving permit of 1934, the holder's page", PAPERS,
        "international driving permit, page 3, Angaben über den Führer",
        "The Police President's stamp, Abteilung III, Kraftverkehrsamt. Name, forename, place of birth, date of birth and residence are all five empty.",
        KURT),
    row("passport-1939-description", "kurt-reisepass-1939-beschreibung.jpg",
        "Kurt's German passport of 1939, the description page", PAPERS,
        "passport, Personenbeschreibung",
        "Occupation Hutmacher, born Berlin 11 May 1912, residence Johannesburg. The wife column and the whole children table are struck through with a single diagonal line.",
        KURT),
    row("passport-1939-signature", "kurt-reisepass-1939-signature.jpg",
        "Kurt's German passport of 1939, the signature page", PAPERS,
        "passport, Unterschrift des Paßinhabers",
        "Signed Israel Kurt Luwinski, over the stamp of the German Consulate in Johannesburg, 26 July 1939.",
        KURT),
    row("passport-1939-validity", "kurt-reisepass-1939-geltung.jpg",
        "Kurt's German passport of 1939, the validity page", PAPERS,
        "passport, Geltungsbereich des Passes",
        "Valid at home and abroad, issued by the German Consulate Johannesburg on 26 July 1939 and void on 25 July 1940 unless extended.",
        KURT),
    row("passport-1939-stamps", "kurt-reisepass-1939-stamps.jpg",
        "Kurt's German passport of 1939, a stamped page", PAPERS,
        "passport, a stamped page",
        "Two German consular stamps and, across them, an oval South African immigration officer's stamp with an officer's initials through it. The year on that stamp is not legible in the photograph and is not guessed.",
        KURT),
    # Johannesburg, 1940. The viewer link is the one /dna/ gives for the filmed record of the same entry.
    row("rosebank-1940-entry-13", "wear-robertson-1940.png",
        "Rosebank parish marriage register, entry 13 of 1940", ROSEBANK,
        "form B.M.D. 3 (Union), entry no. 13 of 1940; the viewer link is the filmed record of the same entry, digital film 008161359, frame 475",
        "Leonard Aubrey Robert Wear, 23, born in England, Army, and Phyllis Agnes Robertson, 25, born in Natal, shorthand typist, married by banns on 7 September 1940. The form has no column for anybody's parents.",
        view="https://www.familysearch.org/ark:/61903/3:1:3Q9M-CS29-J6PZ"),
]

# Pictures the site publishes that are NOT on /snapshots/, each with why. No names in the reasons.
LEFT_OUT = {
    "hero.jpg": "a painting for the cover, not a record",
    "luwinski-lycos-2001.jpg": "a printout of a web search page; it lists names and addresses of people who may be living",
    "szubin-sterbe-index-cover.jpg": "the cover of a register, not a record page",
    "ivone-assento-1922.jpg": "a 1987 copy carrying the signatures of officials, who cannot be shown to be dead; left out in doubt",
}


def read(path):
    with io.open(str(path), encoding="utf-8") as f:
        return json.load(f)


def walk(o):
    if isinstance(o, dict):
        yield o
        for v in o.values():
            yield from walk(v)
    elif isinstance(o, list):
        for v in o:
            yield from walk(v)


def tied(tie, register, subjects, story):
    """The slugs the archive's own data ties to this record."""
    kind = tie[0]
    if kind == "death":
        cite = re.compile(re.escape(tie[1]) + r"(?!\d)")
        return [p["slug"] for p in register
                if any(f.get("ty") == "DEAT" and cite.search(str(f.get("c") or "")) for f in p.get("facts") or [])]
    if kind == "subject":
        pid = str((subjects.get(tie[1]) or {}).get("id"))
        return [p["slug"] for p in register if str(p["id"]) == pid]
    if kind == "story":
        out = []
        for node in walk(story):
            text = node.get("text")
            if isinstance(text, str) and any(tie[1] in str(e.get("why", "")) for e in node.get("evidence") or []):
                out += [s for s in re.findall(r"\(person:([a-z0-9-]+)\)", text) if s not in out]
        return out
    if kind == "married":
        return [p["slug"] for p in register
                if any(f.get("ty") == "MARR" and f.get("date") == tie[1] and tie[2] in str(f.get("place") or "")
                       for f in p.get("facts") or [])]
    raise SystemExit("snapshot_rows: unknown tie %r" % (kind,))


def listed_by_hand():
    """File names the hand-written sources/snapshots.psv already names."""
    out = set()
    psv = ROOT / "sources" / "snapshots.psv"
    if psv.exists():
        for line in psv.read_text(encoding="utf-8").splitlines():
            parts = line.split("|")
            if not line.startswith("#") and len(parts) > 2:
                out.update(p.strip().rsplit("/", 1)[-1] for p in parts[1:3] if p.strip())
    return out


def build():
    register = read(DATA / "register.json")["people"]
    subjects = read(DATA / "page-subjects.json")["subjects"]
    story = read(DATA / "story.json")
    plates = read(ROOT / "data" / "record-plates.json")
    problems, rows = [], []
    for r in ROWS:
        if r["file"] in LEFT_OUT:
            problems.append("%s: listed and also left out" % r["id"])
        if not (PUBLIC / r["file"]).is_file():
            problems.append("%s: %s is not in site/public" % (r["id"], r["file"]))
        slugs = []
        if r["tie"]:
            slugs = tied(r["tie"], register, subjects, story)
            if not slugs:
                problems.append("%s: its tie finds nobody in the archive's data" % r["id"])
        rows.append({"id": r["id"], "entry": "", "page": "/" + r["file"], "title": r["title"], "film": r["film"],
                     "where": r["where"], "view": r["view"], "says": r["says"], "slugs": slugs, "captured": "", "note": ""})
    files = {r["file"] for r in ROWS}
    covered = files | set(LEFT_OUT) | listed_by_hand()
    for p in plates.get("plates", []):
        if p.get("show") and p["file"] not in covered:
            problems.append("data/record-plates.json shows %s: give it a row in sources/snapshots.psv, or a reason in "
                            "LEFT_OUT here" % p["file"])
        if not p.get("show") and p["file"] in files:
            problems.append("%s: data/record-plates.json says it may not be shown" % p["file"])
    return {"note": "Built by tools/snapshot_rows.py. Do not edit by hand.", "rows": rows}, problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    data, problems = build()
    print("snapshot rows: %d record pictures, %d left out with a reason" % (len(data["rows"]), len(LEFT_OUT)))
    for p in problems:
        print("  FAIL", p)
    if problems:
        return 1
    text = json.dumps(data, ensure_ascii=False, indent=1) + "\n"
    if a.check:
        if not OUT.exists() or OUT.read_text(encoding="utf-8") != text:
            print("  FAIL site/src/data/snapshot-rows.json is stale: run tools/snapshot_rows.py and commit it")
            return 1
        return 0
    OUT.write_text(text, encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
