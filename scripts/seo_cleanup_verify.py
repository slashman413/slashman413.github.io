#!/usr/bin/env python3
"""Verify a built site (or the live site) against the seo_cleanup_targets.py CSV.

Per CSV row, asserts the output matches the row's action:
  noindex           → page 200, meta robots has noindex + follow (not nofollow), not in sitemap
  301-to-canonical  → page is a meta-refresh to google_canonical with rel=canonical = target,
                      not in sitemap; the target itself is 200 + self-canonical + indexable
  fix-canonical     → page's rel=canonical is the URL itself
  drop-from-sitemap → URL not in sitemap
  keep              → if protected (impressions > 0 / GB10 page): not noindexed, not redirected
Plus: robots.txt allows every noindex URL (Google must crawl it to see the noindex), and every
sitemap <loc> returns 200, is self-canonical and indexable (no noindex, not a redirect stub).

--site <dir> checks the local build; --live fetches https://slashmantools.us instead.
Prints PASS/FAIL per check and a final "RESULT: PASS" or "RESULT: FAIL"; exit 1 on any failure.
"""
import argparse
import csv
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from seo_cleanup_targets import ORIGIN, page_facts, url_to_file  # noqa: E402

# Project sites served from other GitHub Pages repos under the same domain (layouts/sitemap.xml).
PROJECT_SITES = ("/twse-backtests/",)
UA = "Mozilla/5.0 (X11; Linux aarch64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


class Local:
    def __init__(self, site):
        self.site = site

    def get(self, url):
        if not url.startswith(ORIGIN + "/") and url != ORIGIN:
            return None, ""
        f = url_to_file(self.site, url)
        if not f:
            if urllib.parse.urlparse(url).path.startswith(PROJECT_SITES):
                return Live().get(url)  # served by another Pages repo, not this build
            return 404, ""
        return 200, open(f, encoding="utf-8", errors="replace").read()

    def text(self, path):
        fp = os.path.join(self.site, path.lstrip("/"))
        return open(fp, encoding="utf-8").read() if os.path.isfile(fp) else ""


class Live:
    def __init__(self):
        self.cache = {}

    def get(self, url):
        if url in self.cache:
            return self.cache[url]
        req = urllib.request.Request(url, headers={"User-Agent": UA})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                res = (r.status, r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            res = (e.code, "")
        except Exception as e:  # noqa: BLE001
            res = (0, str(e))
        self.cache[url] = res
        return res

    def text(self, path):
        return self.get(ORIGIN + path)[1]


def sitemap_locs(src):
    locs, seen, todo = set(), set(), ["/sitemap.xml"]
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        t = src.text(p)
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", t):
            if "<sitemapindex" in t:
                if loc.startswith(ORIGIN + "/"):
                    sub = urllib.parse.urlparse(loc).path
                    if isinstance(src, Local) and not os.path.isfile(os.path.join(src.site, sub.lstrip("/"))):
                        # project-site sitemap from another repo (e.g. /twse-backtests/): check it live
                        for l2 in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", Live().text(sub)):
                            locs.add(("live", l2))
                        continue
                    todo.append(sub)
            else:
                locs.add(("src", loc))
    return locs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--site")
    g.add_argument("--live", action="store_true")
    a = ap.parse_args()
    src = Live() if a.live else Local(a.site)
    live = src if a.live else Live()
    fails, passes = [], 0

    def check(ok, msg):
        nonlocal passes
        if ok:
            passes += 1
        else:
            fails.append(msg)
        print(("PASS " if ok else "FAIL ") + msg)

    locs = sitemap_locs(src)
    in_sm = {u for _k, u in locs}
    rows = list(csv.DictReader(open(a.csv, encoding="utf-8")))
    robots = urllib.robotparser.RobotFileParser()
    robots.parse(src.text("/robots.txt").splitlines())

    def fetch(u, which=src):
        return u, which.get(u)
    urls = {r["url"] for r in rows} | {r["google_canonical"] for r in rows if r["action"] == "301-to-canonical"}
    with ThreadPoolExecutor(8) as ex:
        got = dict(ex.map(fetch, sorted(urls)))
        sm_got = dict(ex.map(lambda kv: (kv[1], (live if kv[0] == "live" else src).get(kv[1])), sorted(locs)))

    print("== CSV rows: %d ==" % len(rows))
    for r in rows:
        u, act = r["url"], r["action"]
        st, body = got[u]
        f = page_facts(body) if body else {"canonical": "", "robots": "", "refresh": "", "noindex": False}
        if act == "noindex":
            check(st == 200 and f["noindex"] and "nofollow" not in f["robots"] and "follow" in f["robots"],
                  "noindex %s (status %s, robots=%r)" % (u, st, f["robots"]))
            check(u not in in_sm, "noindex %s absent from sitemap" % u)
            check(robots.can_fetch("Googlebot", u), "robots.txt allows noindex URL %s" % u)
        elif act == "301-to-canonical":
            tgt = r["google_canonical"]
            check(f["refresh"] == tgt and f["canonical"] == tgt,
                  "redirect %s -> %s (refresh=%r canonical=%r)" % (u, tgt, f["refresh"], f["canonical"]))
            check(u not in in_sm, "redirect %s absent from sitemap" % u)
            ts, tb = got[tgt]
            tf = page_facts(tb) if tb else {}
            check(ts == 200 and tf.get("canonical") == tgt and not tf.get("noindex") and not tf.get("refresh"),
                  "redirect target %s is 200/self-canonical/indexable" % tgt)
        elif act == "fix-canonical":
            check(st == 200 and f["canonical"] == u, "fix-canonical %s (canonical=%r)" % (u, f["canonical"]))
        elif act == "drop-from-sitemap":
            check(u not in in_sm, "drop-from-sitemap %s absent from sitemap" % u)
        elif act == "keep":
            if "impressions_90d=" in r["reason"] or "GB10" in r["reason"]:
                was_noindex = "already noindex" in r["reason"]
                check(not f["refresh"] and (was_noindex or not f["noindex"]),
                      "protected keep %s not redirected/noindexed (%s)" % (u, r["reason"]))
        else:
            check(False, "unknown action %r for %s" % (act, u))
    for r in rows:
        if r["action"] in ("noindex", "301-to-canonical") and (
                int(r.get("impressions_90d") or 0) > 0 or "GB10" in r["reason"]):
            check(False, "guard violated: %s has %s and action %s" % (r["url"], r["reason"], r["action"]))

    print("== sitemap: %d <loc> ==" % len(locs))
    for u in sorted(in_sm):
        st, body = sm_got[u]
        f = page_facts(body) if body else {"canonical": "", "robots": "", "refresh": "", "noindex": False}
        check(st == 200 and f["canonical"] == u and not f["noindex"] and not f["refresh"],
              "sitemap %s (status %s, canonical=%r, robots=%r%s)" % (
                  u, st, f["canonical"], f["robots"], ", refresh" if f["refresh"] else ""))

    print("\nSUMMARY: %d passed, %d failed" % (passes, len(fails)))
    print("RESULT: %s" % ("PASS" if not fails else "FAIL"))
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
