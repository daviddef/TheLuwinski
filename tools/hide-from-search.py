#!/usr/bin/env python3
"""Keep the archive's living subject out of search engines.

Asked by the family on 30 November 2026: a search for his name should not lead here. Every built page that
carries the name, in its text, title, description or embedded data, is made `noindex` and loses the
advertising script. It runs at the END of the build, after every gate: the Kit's gates read noindex as «a living
person's page», so they must see the pages as built. The sitemap is then written again (that tool already leaves a
noindex page out) and the check runs. The site's own search index is built earlier, so a reader still finds these
pages from inside the archive.

The pages are found, not listed: a new page that names him is covered the day it is built. An address such as
href="/…/" is not the name, so a menu link does not hide the page it sits on. The shared header and footer must
not carry the name at all: if they did, every page would be hidden, so the run fails above a ceiling instead.

  python3 tools/hide-from-search.py --dist site/dist             hide
  python3 tools/hide-from-search.py --dist site/dist --check     fail if a named page could still be indexed
  python3 tools/hide-from-search.py --selftest                   the check catches what it should
"""
import argparse, pathlib, re, sys, tempfile

NAMES = re.compile(r"\bDerrick\b", re.I)
# More hidden pages than this means the name has got back into the header, the footer or the menu.
CEILING = 0.4
ADDRESS = re.compile(r"""\s(?:href|src|action|srcset|data-(?:href|path|url))\s*=\s*(?:"[^"]*"|'[^']*')""", re.I)
LINKTAG = re.compile(r"<link\b[^>]*>", re.I)
ROBOTS = re.compile(r"""<meta\b[^>]*name=["']robots["'][^>]*>""", re.I)
ADS = re.compile(r"""<script\b[^>]*pagead2\.googlesyndication\.com[^>]*>\s*</script>""", re.I)
TAG = '<meta name="robots" content="noindex">'


def named(html):
    return bool(NAMES.search(ADDRESS.sub(" ", LINKTAG.sub(" ", html))))


def noindexed(html):
    # The sitemap tool reads the first 4000 characters, so the tag has to be there.
    return any("noindex" in m.group(0).lower() for m in ROBOTS.finditer(html[:4000]))


def pages(dist):
    return sorted(dist.rglob("*.html"))


def hide(dist):
    done = total = 0
    for p in pages(dist):
        total += 1
        html = p.read_text(encoding="utf-8")
        if not named(html):
            continue
        done += 1
        new = ADS.sub("", html)
        if not noindexed(new):
            new = ROBOTS.sub("", new)
            new, n = re.subn(r"(<head\b[^>]*>)", lambda m: m.group(1) + TAG, new, count=1, flags=re.I)
            if not n:                                   # a page with no head: put the tag first
                new = TAG + new
        if new != html:
            p.write_text(new, encoding="utf-8")
    print(f"hide-from-search: {done} of {total} pages carry the name and are noindex, without the ad script")
    return 0


def check(dist):
    problems, hidden, total = [], [], 0
    for p in pages(dist):
        total += 1
        html = p.read_text(encoding="utf-8")
        if not named(html):
            continue
        rel = p.relative_to(dist).as_posix()
        hidden.append(rel)
        if not noindexed(html):
            problems.append(f"{rel}: carries the name and is not noindex")
        if "pagead2.googlesyndication.com" in html:
            problems.append(f"{rel}: carries the name and loads the ad script")
    sitemap = dist / "sitemap.xml"
    if not sitemap.exists():
        problems.append("sitemap.xml is missing")
    else:
        listed = set(re.findall(r"<loc>\s*https?://[^/<]+/([^<]*?)\s*</loc>", sitemap.read_text(encoding="utf-8")))
        for rel in hidden:
            url = rel[: -len("index.html")] if rel.endswith("index.html") else rel
            if url in listed:
                problems.append(f"{rel}: carries the name and is in the sitemap")
    if total and len(hidden) > total * CEILING:
        problems.append(f"{len(hidden)} of {total} pages carry the name: it is back in the header, footer or menu")
    for x in problems[:40]:
        print("  " + x)
    print(f"hide-from-search check: {total} pages, {len(hidden)} carry the name; " +
          (f"FAIL ({len(problems)})" if problems else "ok"))
    return 1 if problems else 0


def selftest():
    ad = '<script async src="https://pagead2.googlesyndication.com/x.js" crossorigin="anonymous"></script>'
    plain = f'<html><head><title>A place</title>{ad}</head><body><a href="/derrick/">The join</a></body></html>'
    about = f"<html><head><title>x</title>{ad}</head><body><main>Derrick</main></body></html>"

    def run(extra=None, in_map="", fix=True, spoil=None):
        with tempfile.TemporaryDirectory() as t:
            d = pathlib.Path(t)
            for i in range(4):
                (d / f"p{i}").mkdir()
                (d / f"p{i}" / "index.html").write_text(plain, encoding="utf-8")
            (d / "s").mkdir()
            (d / "s" / "index.html").write_text(extra or about, encoding="utf-8")
            (d / "sitemap.xml").write_text(f"<urlset><url><loc>https://x.test/p0/</loc></url>{in_map}</urlset>", encoding="utf-8")
            if fix:
                hide(d)
            if spoil:
                spoil(d)
            return check(d), (d / "p0" / "index.html").read_text(encoding="utf-8")

    code, untouched = run()
    cases = [("a clean build passes", code == 0),
             ("a link address does not hide a page", untouched == plain),
             ("an unhidden page is caught", run(fix=False)[0] == 1),
             ("a name in a description is hidden", run(extra='<html><head><meta name="description" content="Derrick"></head></html>')[0] == 0),
             ("a hidden page left in the sitemap is caught", run(in_map="<url><loc>https://x.test/s/</loc></url>")[0] == 1),
             ("an ad script put back is caught", run(spoil=lambda d: (d / "s" / "index.html").write_text(
                 (d / "s" / "index.html").read_text(encoding="utf-8").replace("</head>", ad + "</head>"), encoding="utf-8"))[0] == 1),
             ("the name on every page is caught", run(spoil=lambda d: [(d / f"p{i}" / "index.html").write_text(
                 f"<html><head>{TAG}</head><footer>Derrick</footer></html>", encoding="utf-8") for i in range(4)])[0] == 1)]
    for what, ok in cases:
        print(("  ok    " if ok else "  FAIL  ") + what)
    return 0 if all(ok for _, ok in cases) else 1


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--dist", default="site/dist")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    a = ap.parse_args()
    if a.selftest:
        sys.exit(selftest())
    dist = pathlib.Path(a.dist)
    if not pages(dist):
        sys.exit(f"hide-from-search: no built pages in {dist}")
    sys.exit(check(dist) if a.check else hide(dist))
