#!/usr/bin/env python3
"""The gate. Fails (exit 1) rather than warning, because a tree page that lies is worse than none.

    check_tree_page.py --tree build/tree.json --atlas-data build/atlas-data.json [--page site/public/roots/index.html]
"""
import argparse, json, sys, datetime, re
NOW = datetime.date.today().year
_NUM = r'[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?'
_ARGS = {'M': 2, 'L': 2, 'H': 1, 'V': 1, 'C': 6, 'S': 4, 'Q': 4, 'T': 2, 'A': 7, 'Z': 0}
def bad_path(d):
    """Why a flag's <path d="..."> would make a browser log "attribute d: Expected number", or None if it parses.
    Checks only what a browser rejects: stray text (NaN, undefined), a path that does not start with a move, and, for paths
    without arcs (whose flags may be written fused: 'a1 1 0 011 1'), a run of numbers that is not a whole number of arguments."""
    tok = re.compile(r'[MmLlHhVvCcSsQqTtAaZz]|' + _NUM)
    if re.sub(r'[\s,]+', '', tok.sub('', d)): return 'stray text %r' % re.sub(r'[\s,]+', '', tok.sub('', d))[:20]
    t = tok.findall(d)
    if not t: return None
    if t[0] not in 'Mm': return 'does not start with a move'
    if re.search('[Aa]', d): return None
    i, cmd = 0, None
    while i < len(t):
        if t[i].isalpha():
            cmd = t[i].upper(); i += 1
            if cmd == 'Z': continue
        j = i
        while j < len(t) and not t[j].isalpha(): j += 1
        if (j - i) % _ARGS[cmd]: return 'command %s has %d numbers, not a multiple of %d' % (cmd, j - i, _ARGS[cmd])
        i = j
    return None
def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--tree', required=True); ap.add_argument('--atlas-data', required=True); ap.add_argument('--page')
    a = ap.parse_args()
    t = json.load(open(a.tree)); at = json.load(open(a.atlas_data))
    P = {p['id']: p for p in t['people']}; places = {p['n'] for p in at['places']}
    errs = []; warn = []
    pol = (t.get('meta') or {}).get('living', 'omit')
    for p in P.values():
        for k in ('bp', 'dp'):
            if p.get(k) and p[k] not in places: errs.append('%s: place %r is not in atlas-data' % (p['id'], p[k]))
        for st in (p.get('route') or []):
            if st[0] not in places: errs.append('%s: route stop %r is not in atlas-data' % (p['id'], st[0]))
        if not p.get('bp'): errs.append('%s has no birth place' % p['id'])
        if p.get('by') is None: errs.append('%s has no birth year' % p['id'])
        if p.get('dy') is not None and p['by'] is not None and not (p['by'] <= p['dy'] <= p['by'] + 125): errs.append('%s: impossible life %s-%s' % (p['id'], p['by'], p['dy']))
        if p['by'] and p['by'] > NOW: errs.append('%s born in the future' % p['id'])
        for k in ('father', 'mother'):
            if p.get(k) and p[k] not in P: errs.append('%s: %s %s missing' % (p['id'], k, p[k]))
            elif p.get(k) and p['id'] not in P[p[k]]['kids']: errs.append('%s: %s does not list them as a child' % (p['id'], p[k]))
        for c in p['kids']:
            if c not in P: errs.append('%s: child %s missing' % (p['id'], c))
        # a place of death that is not drawn stays not drawn: no place beside the flag that says there is none, no move to it
        if p.get('dpu') and (p.get('dp') or p.get('my')): errs.append('%s: marked as having no death place drawn (dpu) but carries dp or a move year' % p['id'])
        if p.get('dpt') and not p.get('dpu'): errs.append('%s: carries the words of an unplaced death place (dpt) without dpu' % p['id'])
        if p.get('my') and not p.get('dp'): errs.append('%s: has a move year and no place moved to' % p['id'])
        if p.get('dy') is None:   # living
            if pol == 'omit': errs.append('%s is living but the policy is omit' % p['id'])
            if p.get('given') or p.get('occ') or p.get('srcs') or p.get('dp') or p.get('dpt') or p.get('dya') or p.get('slug'): errs.append('%s is living and carries personal details' % p['id'])
            if p.get('hid') != 1: errs.append('%s is living but not marked hid: 1, so the viewer would draw them with years instead of «Living <surname>»' % p['id'])
        elif p['by'] and p['by'] > NOW - 100 and p['dy'] is None: errs.append('%s recent birth without death' % p['id'])
    if t.get('focus') not in P: errs.append('focus person %r is not in the tree' % t.get('focus'))
    # a flag whose SVG path data is broken fills the viewer's console with "Expected number" errors on every page that draws it.
    # The art is the Atlas's (site/public/fl, built by its build.py); a stale or hand-edited checkout is the usual cause.
    for fid, (vb, body) in zip(at.get('fid') or [], at.get('flags') or []):
        for m in re.finditer(r'\bd="([^"]*)"', body):
            why = bad_path(m.group(1))
            if why: errs.append('flag %s: path data a browser rejects (%s, near %r): update the Record Atlas checkout (git pull) and run its scripts/build.py so site/public/fl is rebuilt, then rebuild this page' % (fid, why, m.group(1)[:30])); break
    gaps = [p['n'] for p in at['places'] if not p['id']]
    if gaps: warn.append('places not in the Atlas yet: ' + ', '.join(gaps))
    if a.page:
        h = open(a.page, encoding='utf-8').read()
        for ph in ('/*ATLAS_DATA*/null', '/*TREE_DATA*/null', '<!--EXT:', '/*EXT:'):
            if ph in h: errs.append('page still contains placeholder ' + ph)
        if len(h.encode()) > 12_000_000: errs.append('page is over 12 MB')
        living_given = [p for p in t['people'] if p.get('dy') is None and p.get('given')]
        if living_given: errs.append('living given names are in the page')
    for w in warn: print('warn:', w)
    for e in errs[:40]: print('FAIL:', e)
    print('%d people, %d places, %d problems' % (len(P), len(places), len(errs)))
    sys.exit(1 if errs else 0)
if __name__ == '__main__': main()
