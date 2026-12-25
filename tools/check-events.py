#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gate for «What was happening around them» and the snapshot pictures on a person's page (27 December 2026).

    python3 ../tools/check-events.py --dist dist            # from site/ (what the deploy and `npm run check:events` run)
    python3 ../tools/check-events.py --selftest

  events    src/data/atlas-events.json holds exactly the events the Roots & Routes slice (data/tree-page/atlas-data.json) names at its
            places, each with a name, a type and a from / to year. OFFLINE: the Atlas itself is not in CI; `npm run check:events:atlas`
            (the kit's build_atlas_events.py --check, which needs the Record Atlas checkout) says the file is what the Atlas gives.
  living    NO page that is data-living, noindex or a placeholder carries a «world» section (class wa) or a snapshot (class snp):
            the kit does not draw the slots for them and this archive does not compute them, and this gate reads the built pages to
            say so. A page that carries either must be indexable and in story mode.
  years     every event a page draws is one the file holds, and its dates are the file's (a page cannot print an event the data lacks).

EXIT CODES. 0 passed, 1 failed, 2 could not look (no dist, no slice): "I could not look" is not a pass.
"""
import argparse, html, json, os, re, sys, tempfile, shutil, pathlib

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
SLICE = ROOT / "data" / "tree-page" / "atlas-data.json"
EVENTS = ROOT / "site" / "src" / "data" / "atlas-events.json"


def check_events(slice_path, events_path):
    out = []
    sl = json.load(open(slice_path, encoding="utf-8"))
    ev = json.load(open(events_path, encoding="utf-8"))
    want = {i for p in sl["places"] for i in p.get("ev", [])}
    for i in sorted(want - set(ev)):
        out.append(f"events: the slice names {i} at a place and atlas-events.json does not hold it")
    for i in sorted(set(ev) - want):
        out.append(f"events: atlas-events.json holds {i}, which no place of the slice names (rebuild it)")
    for i, e in sorted(ev.items()):
        if not (e.get("name") and e.get("type") and isinstance(e.get("from"), int) and isinstance(e.get("to"), int) and e["from"] <= e["to"]):
            out.append(f"events: {i} lacks a name, a type or a from/to year")
    return out


def pages(dist):
    for root, _d, files in os.walk(dist):
        for f in files:
            if f == "index.html":
                yield os.path.join(root, f)


def check_dist(dist, events_path):
    out, drawn, withworld, withsnap = [], 0, 0, 0
    ev = json.load(open(events_path, encoding="utf-8"))
    names = {e["name"]: e for e in ev.values()}
    for p in pages(dist):
        rel = "/" + os.path.relpath(os.path.dirname(p), dist).replace(os.sep, "/") + "/"
        if not rel.startswith("/people/"):
            continue
        h = open(p, encoding="utf-8").read()
        drawn += 1
        art = re.search(r'<article class="ppage"[^>]*>', h)
        if not art:
            continue
        tag = art.group(0)
        living = 'data-living="1"' in tag
        noindex = bool(re.search(r'<meta[^>]+name="robots"[^>]+noindex', h))
        has_world = bool(re.search(r'class="wa"[ >]', h))
        has_snap = bool(re.search(r'class="[^"]*\bsnp\b', h))
        if has_world:
            withworld += 1
        if has_snap:
            withsnap += 1
        if (living or noindex) and (has_world or has_snap):
            out.append(f"living: {rel} is {'living' if living else 'noindex'} and carries {'a world section' if has_world else 'a snapshot'}")
        if has_world and 'data-mode="story"' not in tag:
            out.append(f"living: {rel} draws a world section outside story mode")
        for name in re.findall(r'<h3 class="wa-name"[^>]*>(.*?)</h3>', h):
            if html.unescape(re.sub(r"<[^>]+>", "", name)) not in names:
                out.append(f"years: {rel} prints an event ({name}) that atlas-events.json does not hold")
    return out, drawn, withworld, withsnap


def selftest():
    td = pathlib.Path(tempfile.mkdtemp())
    try:
        (td / "sl.json").write_text(json.dumps({"places": [{"n": "A", "ev": ["x"]}]}))
        good = {"x": {"name": "X", "type": "epidemic", "from": 1, "to": 2}}
        (td / "ev.json").write_text(json.dumps(good))
        assert check_events(td / "sl.json", td / "ev.json") == [], "a good file passes"
        (td / "ev.json").write_text(json.dumps({}))
        assert check_events(td / "sl.json", td / "ev.json"), "a missing event is caught"
        (td / "ev.json").write_text(json.dumps({**good, "y": good["x"]}))
        assert check_events(td / "sl.json", td / "ev.json"), "an extra event is caught"
        (td / "ev.json").write_text(json.dumps({"x": {"name": "X", "type": "epidemic", "from": 3, "to": 2}}))
        assert check_events(td / "sl.json", td / "ev.json"), "a backwards span is caught"
        (td / "ev.json").write_text(json.dumps(good))
        for bad, label in (('<article class="ppage" data-mode="story" data-living="1"><div class="wa" data-astro-cid-x></div></article>', "a world section on a living page"),
                           ('<article class="ppage" data-mode="story" data-living="1"><figure class="snp snp-compact"></figure></article>', "a snapshot on a living page"),
                           ('<meta name="robots" content="noindex"><article class="ppage" data-mode="story" data-living="0"><div class="wa" data-astro-cid-x></div></article>', "a world section on a noindex page"),
                           ('<article class="ppage" data-mode="chart" data-living="0"><div class="wa" data-astro-cid-x></div></article>', "a world section outside story mode"),
                           ('<article class="ppage" data-mode="story" data-living="0"><div class="wa" data-astro-cid-x><h3 class="wa-name" data-astro-cid-x>Nope</h3></div></article>', "an event the data lacks")):
            d = td / "d"
            shutil.rmtree(d, ignore_errors=True)
            (d / "people" / "t").mkdir(parents=True)
            (d / "people" / "t" / "index.html").write_text(bad)
            res = check_dist(str(d), td / "ev.json")[0]
            assert res, f"{label} is caught"
        d = td / "d"
        shutil.rmtree(d, ignore_errors=True)
        (d / "people" / "t").mkdir(parents=True)
        (d / "people" / "t" / "index.html").write_text('<article class="ppage" data-mode="story" data-living="0"><div class="wa" data-astro-cid-x><h3 class="wa-name" data-astro-cid-x>X</h3></div><figure class="snp"></figure></article>')
        assert check_dist(str(d), td / "ev.json")[0] == [], "a dead, indexed, story page with a world section and a snapshot passes"
    finally:
        shutil.rmtree(td, ignore_errors=True)
    print("check-events: selftest ok (every planted fault caught, the clean copy passes)")
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dist")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args(argv)
    if a.selftest:
        return selftest()
    if not (SLICE.exists() and EVENTS.exists()):
        print("check-events: could not look (no slice or no atlas-events.json)")
        return 2
    prob = check_events(SLICE, EVENTS)
    drawn = ww = ws = 0
    if a.dist:
        if not os.path.isdir(a.dist):
            print("check-events: could not look (no dist)")
            return 2
        more, drawn, ww, ws = check_dist(a.dist, EVENTS)
        prob += more
    for p in prob:
        print("  FAIL  " + p)
    if prob:
        print(f"check-events: FAIL ({len(prob)})")
        return 1
    print(f"check-events: ok ({len(json.load(open(EVENTS)))} events match the slice; {drawn} person pages read, {ww} with a world section, {ws} with snapshots; none on a living or noindex page)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
