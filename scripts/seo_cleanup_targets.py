#!/usr/bin/env python3
"""Build the SEO cleanup target list for slashmantools.us from Search Console + the built site.

Inputs
  (a) Search Console for sc-domain:slashmantools.us
      - URL Inspection API (coverageState, googleCanonical, userCanonical) for every URL we know:
        every HTML page in the built site, every sitemap <loc>, every page with GSC impressions,
        and every URL in an optional Page-indexing export (--export, CSV from the GSC UI).
      - Search Analytics, last 90 days, dimension=page (impressions guard).
  (b) The built site (Hugo `public/`) and its sitemap.xml (sitemap index + per-language sitemaps).

Output CSV columns: url, gsc_state, google_canonical, declared_canonical, in_sitemap, http_status,
action, reason, impressions_90d.
Actions: 301-to-canonical | noindex | fix-canonical | drop-from-sitemap | keep.

Hard guard: a URL with impressions > 0 in the last 90 days, or a GB10 / DGX Spark cluster page
(any language copy), is never given noindex or a redirect; it is marked `keep` with the reason.

--write-data also writes data/seo_cleanup.json, which the Hugo templates read
(layouts/partials/meta.html, hreflang.html, sitemap.xml, _default/baseof.html).

The OAuth token is read from --token and is never printed; error strings are redacted.
Inspection results are cached in --cache so a re-run does not spend the 2000/day quota again.
"""
import argparse
import csv
import datetime as dt
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

ORIGIN = "https://slashmantools.us"
PROPERTY = "sc-domain:slashmantools.us"
TARGET_STATES = {
    "Duplicate without user-selected canonical",
    "Duplicate, Google chose different canonical than user",
    "Alternate page with proper canonical tag",
    "Crawled - currently not indexed",
    "Discovered - currently not indexed",
    "Soft 404",
}
LOCALES = ("zh-tw", "zh-cn", "ja", "es")
# The 9 GB10 / DGX Spark cluster pages (goal-24b0a199 checkpoint_snapshot.py GB10_FALLBACK).
GB10_PAGES = [
    "/blog/dgx-spark-which-llms-fit-128gb/", "/blog/dgx-spark-kit/", "/blog/docker-vs-systemd-gb10/",
    "/blog/gb10-local-llm-server-checklist/", "/blog/watching-a-home-dgx-llm-server/",
    "/blog/deploy-qwen-35b-dgx-spark-tutorial-bppdqp/",
    "/blog/dgx-spark-vs-cloud-llm-services-analysis-bppdqp/",
    "/blog/local-llm-deployment-dgx-spark-guide-2026/",
    "/blog/self-hosting-llm-dgx-spark-complete-guide/",
]
GB10_RE = re.compile(r"gb10|dgx", re.I)
NEW_PAGE_DAYS = 28  # "Discovered/Crawled - not indexed" on a page younger than this is just "not yet"

_SECRETS = []


def redact(s):
    s = str(s)
    for sec in _SECRETS:
        if sec:
            s = s.replace(sec, "[REDACTED]")
    return re.sub(r"ya29\.[\w\-.]+", "[REDACTED]", s)


# ---------------------------------------------------------------- Search Console
class GSC:
    def __init__(self, token_file, prop):
        with open(os.path.expanduser(token_file)) as f:
            tok = json.load(f)
        for k in ("refresh_token", "client_secret"):
            _SECRETS.append(tok.get(k))
        body = urllib.parse.urlencode({
            "client_id": tok["client_id"], "client_secret": tok["client_secret"],
            "refresh_token": tok["refresh_token"], "grant_type": "refresh_token"}).encode()
        req = urllib.request.Request(tok.get("token_uri", "https://oauth2.googleapis.com/token"), data=body)
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                self.access = json.load(r)["access_token"]
        except urllib.error.HTTPError as e:
            raise SystemExit("GSC token refresh failed: HTTP %s %s" % (e.code, redact(e.read()[:300])))
        _SECRETS.append(self.access)
        self.scopes = tok.get("scopes") or tok.get("scope")
        self.prop = prop

    def call(self, method, url, payload=None):
        data = json.dumps(payload).encode() if payload is not None else None
        req = urllib.request.Request(url, data=data, method=method,
                                     headers={"Authorization": "Bearer " + self.access,
                                              "Content-Type": "application/json"})
        for attempt in range(4):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    raw = r.read()
                    return r.status, (json.loads(raw) if raw.strip() else {})
            except urllib.error.HTTPError as e:
                raw = e.read()
                if e.code in (429, 500, 503) and attempt < 3:
                    time.sleep(5 * (attempt + 1))
                    continue
                try:
                    return e.code, json.loads(raw)
                except ValueError:
                    return e.code, {"raw": redact(raw[:500])}

    def impressions_90d(self, end):
        start = end - dt.timedelta(days=89)
        url = ("https://searchconsole.googleapis.com/webmasters/v3/sites/%s/searchAnalytics/query"
               % urllib.parse.quote(self.prop, safe=""))
        out, start_row = {}, 0
        while True:
            st, d = self.call("POST", url, {"startDate": start.isoformat(), "endDate": end.isoformat(),
                                            "dimensions": ["page"], "rowLimit": 25000,
                                            "startRow": start_row, "dataState": "all"})
            if st != 200:
                raise SystemExit("searchAnalytics HTTP %s: %s" % (st, redact(json.dumps(d)[:400])))
            rows = d.get("rows", [])
            for r in rows:
                out[r["keys"][0]] = out.get(r["keys"][0], 0) + int(r.get("impressions", 0))
            if len(rows) < 25000:
                return out, (start.isoformat(), end.isoformat())
            start_row += 25000

    def inspect(self, url):
        st, d = self.call("POST", "https://searchconsole.googleapis.com/v1/urlInspection/index:inspect",
                          {"inspectionUrl": url, "siteUrl": self.prop, "languageCode": "en-US"})
        if st != 200:
            return {"error": "HTTP %s %s" % (st, redact(json.dumps(d)[:300]))}
        r = d.get("inspectionResult", {}).get("indexStatusResult", {})
        return {"coverageState": r.get("coverageState", ""), "verdict": r.get("verdict", ""),
                "googleCanonical": r.get("googleCanonical", ""), "userCanonical": r.get("userCanonical", ""),
                "robotsTxtState": r.get("robotsTxtState", ""), "indexingState": r.get("indexingState", ""),
                "pageFetchState": r.get("pageFetchState", ""), "lastCrawlTime": r.get("lastCrawlTime", ""),
                "inspectedAt": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}


# ---------------------------------------------------------------- built site
CANON_RE = re.compile(r'<link[^>]+rel="?canonical"?[^>]*>', re.I)
HREF_RE = re.compile(r'href="?([^" >]+)', re.I)
ROBOTS_RE = re.compile(r'<meta[^>]+name="?robots"?[^>]*>', re.I)
CONTENT_RE = re.compile(r'content="?([^">]+)', re.I)
REFRESH_RE = re.compile(r'<meta[^>]+http-equiv="?refresh"?[^>]*>', re.I)


def page_facts(text):
    canon = ""
    m = CANON_RE.search(text)
    if m:
        h = HREF_RE.search(m.group(0))
        canon = html.unescape(h.group(1)) if h else ""
    robots = ""
    m = ROBOTS_RE.search(text)
    if m:
        c = CONTENT_RE.search(m.group(0))
        robots = c.group(1).lower() if c else ""
    refresh = ""
    m = REFRESH_RE.search(text)
    if m:
        c = CONTENT_RE.search(m.group(0))
        if c and "url=" in c.group(1).lower():
            refresh = html.unescape(c.group(1).split("=", 1)[1].strip())
    return {"canonical": canon, "robots": robots, "refresh": refresh,
            "noindex": "noindex" in robots}


def url_to_file(site, path):
    p = urllib.parse.urlparse(path).path
    p = urllib.parse.unquote(p)
    cand = [os.path.join(site, p.lstrip("/"))]
    if p.endswith("/"):
        cand = [os.path.join(site, p.lstrip("/"), "index.html")]
    else:
        cand.append(os.path.join(site, p.lstrip("/"), "index.html"))
    for c in cand:
        if os.path.isfile(c):
            return c
    return None


def scan_site(site):
    pages = {}
    for root, _dirs, files in os.walk(site):
        for fn in files:
            if not fn.endswith(".html"):
                continue
            fp = os.path.join(root, fn)
            rel = os.path.relpath(fp, site).replace(os.sep, "/")
            if rel == "404.html" or rel.startswith(("shared/", "js/", "tappay-web-module/")):
                continue
            path = "/" + (rel[:-len("index.html")] if rel.endswith("index.html") else rel)
            with open(fp, encoding="utf-8", errors="replace") as f:
                pages[ORIGIN + path] = page_facts(f.read())
    return pages


def read_sitemaps(site):
    locs, seen = set(), set()

    def walk(fp):
        if fp in seen or not os.path.isfile(fp):
            return
        seen.add(fp)
        text = open(fp, encoding="utf-8").read()
        for loc in re.findall(r"<loc>\s*([^<\s]+)\s*</loc>", text):
            loc = html.unescape(loc)
            if "<sitemapindex" in text:
                if loc.startswith(ORIGIN + "/") and url_to_file(site, loc):
                    walk(url_to_file(site, loc))
            else:
                locs.add(loc)
    walk(os.path.join(site, "sitemap.xml"))
    return locs


def page_dates(repo):
    """slug -> date of the EN blog post (front matter), to avoid judging brand-new posts."""
    out = {}
    bdir = os.path.join(repo, "content", "blog")
    for slug in os.listdir(bdir) if os.path.isdir(bdir) else []:
        fp = os.path.join(bdir, slug, "index.md")
        if not os.path.isfile(fp):
            continue
        head = open(fp, encoding="utf-8", errors="replace").read(3000)
        m = re.search(r"^date:\s*['\"]?(\d{4}-\d{2}-\d{2})", head, re.M)
        sm = re.search(r"^slug:\s*['\"]?([^'\"\n]+)", head, re.M)
        if m:
            out[(sm.group(1).strip() if sm else slug)] = dt.date.fromisoformat(m.group(1))
            out.setdefault(slug, dt.date.fromisoformat(m.group(1)))
    return out


def gb10_paths(repo):
    """The 9 named cluster pages plus any blog slug/title matching gb10|dgx, in every language."""
    base = set(GB10_PAGES)
    bdir = os.path.join(repo, "content", "blog")
    for slug in os.listdir(bdir) if os.path.isdir(bdir) else []:
        fp = os.path.join(bdir, slug, "index.md")
        if os.path.isfile(fp):
            head = open(fp, encoding="utf-8", errors="replace").read(2000)
            t = re.search(r"^title:\s*(.+)$", head, re.M)
            if GB10_RE.search(slug) or (t and GB10_RE.search(t.group(1))):
                base.add("/blog/%s/" % slug)
    allp = set(base)
    for p in base:
        for loc in LOCALES + ("en",):
            allp.add("/%s%s" % (loc, p))
    return allp


# ---------------------------------------------------------------- decision
def locale_of(path):
    seg = path.strip("/").split("/", 1)[0]
    return seg if seg in LOCALES else ("en-prefix" if seg == "en" else "")


def norm(u):
    return (u or "").strip()


def decide(url, gsc_state, gcanon, page, in_sitemap, impressions, protected, dates, today):
    """Return (action, reason)."""
    path = urllib.parse.urlparse(url).path
    if protected:
        if page is not None and page["noindex"]:
            return "keep", protected + "; page already noindex before this change (%s)" % page["robots"]
        return "keep", protected
    if page is None:
        if in_sitemap:
            return "drop-from-sitemap", "listed in sitemap but no page in the build"
        return "keep", "URL not in the current build (already gone/404); nothing to deindex in code"
    if page["refresh"]:
        return "keep", "already a meta-refresh redirect to %s" % page["refresh"]
    declared = page["canonical"]
    self_canon = norm(declared) == url
    if page["noindex"]:
        if in_sitemap:
            return "drop-from-sitemap", "page already noindex"
        return "keep", "page already noindex (%s)" % page["robots"]
    if gsc_state == "Alternate page with proper canonical tag":
        if in_sitemap:
            return "drop-from-sitemap", "Google treats it as an alternate of %s" % (gcanon or declared)
        return "keep", "correct alternate; canonical already points elsewhere"
    loc = locale_of(path)
    if gsc_state in ("Duplicate, Google chose different canonical than user",
                     "Duplicate without user-selected canonical"):
        if declared and not self_canon and norm(declared) != norm(gcanon):
            return "fix-canonical", "declared canonical %s is not self; Google picked %s" % (declared, gcanon)
        if not declared:
            return "fix-canonical", "no rel=canonical in the built page"
        if loc in LOCALES or loc == "en-prefix":
            return "noindex", "locale copy duplicates %s per Google" % (gcanon or "the EN page")
        g = norm(gcanon)
        if g.startswith(ORIGIN + "/") and g != url:
            return "301-to-canonical", "Google chose %s as canonical" % g
        return "noindex", "duplicate per Google (canonical %s)" % (gcanon or "unknown")
    if gsc_state == "Soft 404":
        return "noindex", "Google sees a soft 404 (thin/empty page)"
    if gsc_state in ("Crawled - currently not indexed", "Discovered - currently not indexed"):
        slug = path.rstrip("/").rsplit("/", 1)[-1]
        d = dates.get(slug)
        if d and (today - d).days < NEW_PAGE_DAYS and loc == "":
            return "keep", "published %s (<%d days); too new to call low-value" % (d, NEW_PAGE_DAYS)
        if path in ("/", "/blog/") or path.count("/") <= 1 and loc == "" and not path.startswith("/blog"):
            return "keep", "site hub/tool page; not a low-value article"
        if loc == "" and not path.startswith(("/blog/", "/news/", "/categories/", "/content-map/")):
            return "keep", "tool/landing page; kept indexable"
        return "noindex", "Google %s; zero impressions in 90d" % gsc_state.lower()
    return "keep", "state not targeted"


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ap.add_argument("--site", default=None, help="built site dir (default <repo>/public)")
    ap.add_argument("--token", default="~/.priv/slashman413_gsc_token.json")
    ap.add_argument("--property", default=PROPERTY)
    ap.add_argument("--cache", required=True, help="JSON cache of inspection results + impressions")
    ap.add_argument("--export", action="append", default=[],
                    help="GSC Page-indexing drilldown CSV export: STATE=path.csv (repeatable)")
    ap.add_argument("--out", required=True)
    ap.add_argument("--write-data", action="store_true", help="write <repo>/data/seo_cleanup.json")
    ap.add_argument("--offline", action="store_true", help="use only the cache, no API calls")
    ap.add_argument("--workers", type=int, default=6)
    a = ap.parse_args()
    site = a.site or os.path.join(a.repo, "public")
    today = dt.date.today()

    cache = json.load(open(a.cache)) if os.path.isfile(a.cache) else {"inspect": {}, "impressions": {}}
    pages = scan_site(site)
    sitemap = read_sitemaps(site)
    gsc = None if a.offline else GSC(a.token, a.property)

    if gsc:
        imp, window = gsc.impressions_90d(today - dt.timedelta(days=2))
        cache["impressions"], cache["impressions_window"] = imp, window
    imp = cache.get("impressions", {})

    export_state = {}
    for spec in a.export:
        state, fp = spec.split("=", 1)
        with open(fp, encoding="utf-8-sig") as f:
            for row in csv.reader(f):
                if row and row[0].startswith("http"):
                    export_state[row[0]] = state

    urls = sorted({u for u, p in pages.items() if not p["refresh"]} | sitemap
                  | {u for u in imp if u.startswith(ORIGIN)} | set(export_state))
    todo = [u for u in urls if u not in cache["inspect"] or "error" in cache["inspect"][u]]
    if gsc and todo:
        print("inspecting %d URLs (%d cached)" % (len(todo), len(urls) - len(todo)), file=sys.stderr)

        def one(u):
            time.sleep(0.2)  # API latency (~5-10 s) keeps this far under 600/min
            return u, gsc.inspect(u)
        with ThreadPoolExecutor(a.workers) as ex:
            for n, (u, res) in enumerate(ex.map(one, todo), 1):
                cache["inspect"][u] = res
                if n % 50 == 0:
                    json.dump(cache, open(a.cache, "w"), indent=1)
                    print("  %d/%d" % (n, len(todo)), file=sys.stderr)
        json.dump(cache, open(a.cache, "w"), indent=1)

    gb10 = gb10_paths(a.repo)
    dates = page_dates(a.repo)
    rows, errors = [], 0
    for u in urls:
        ins = cache["inspect"].get(u, {})
        if "error" in ins:
            errors += 1
        state = ins.get("coverageState") or export_state.get(u, "")
        sm_bad_canon = (u in sitemap and u in pages and not pages[u]["refresh"]
                        and norm(pages[u]["canonical"]) != u)
        if state not in TARGET_STATES and not sm_bad_canon:
            continue
        path = urllib.parse.urlparse(u).path
        page = pages.get(u)
        f = url_to_file(site, u)
        http_status = (301 if page and page["refresh"] else 200) if f else 404
        if f and page is None:
            page = page_facts(open(f, encoding="utf-8", errors="replace").read())
        prot = []
        if imp.get(u, 0) > 0:
            prot.append("impressions_90d=%d > 0" % imp[u])
        if path in gb10:
            prot.append("GB10/DGX Spark cluster page")
        if sm_bad_canon and state not in TARGET_STATES:
            action, reason = "fix-canonical", "sitemap URL whose built rel=canonical is %r, not itself" % (
                pages[u]["canonical"])
        else:
            action, reason = decide(u, state, ins.get("googleCanonical", ""), page, u in sitemap,
                                    imp.get(u, 0), "; ".join(prot), dates, today)
            if action == "keep" and sm_bad_canon:  # kept indexable, so its canonical must be itself
                action, reason = "fix-canonical", reason + "; built rel=canonical %r is not itself" % (
                    pages[u]["canonical"])
        rows.append({"url": u, "gsc_state": state, "google_canonical": ins.get("googleCanonical", ""),
                     "declared_canonical": (page or {}).get("canonical", ""),
                     "in_sitemap": "yes" if u in sitemap else "no", "http_status": http_status,
                     "action": action, "reason": reason, "impressions_90d": imp.get(u, 0)})

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    cols = ["url", "gsc_state", "google_canonical", "declared_canonical", "in_sitemap", "http_status",
            "action", "reason", "impressions_90d"]
    with open(a.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    counts = {}
    for r in rows:
        counts[r["action"]] = counts.get(r["action"], 0) + 1
    states = {}
    for u in urls:
        s = cache["inspect"].get(u, {}).get("coverageState") or ("ERROR" if "error" in cache["inspect"].get(u, {}) else "")
        states[s] = states.get(s, 0) + 1
    print(json.dumps({"inspected_urls": len(urls), "inspection_errors": errors, "coverage_states": states,
                      "target_rows": len(rows), "actions": counts,
                      "impressions_window": cache.get("impressions_window")}, indent=1))

    def paths(u):
        """Decoded path plus its percent-encoded form (Hugo's .RelPermalink encodes non-ASCII)."""
        p = urllib.parse.unquote(urllib.parse.urlparse(u).path)
        return {p, urllib.parse.quote(p, safe="/-_.~")}

    if a.write_data:
        data = {"_generated": "scripts/seo_cleanup_targets.py %s" % today.isoformat(),
                "noindex": sorted({p for r in rows if r["action"] == "noindex" for p in paths(r["url"])}),
                "redirect": {p: r["google_canonical"] for r in rows if r["action"] == "301-to-canonical"
                             for p in paths(r["url"])},
                "drop_from_sitemap": sorted({p for r in rows if r["action"] == "drop-from-sitemap"
                                             for p in paths(r["url"])})}
        with open(os.path.join(a.repo, "data", "seo_cleanup.json"), "w") as f:
            json.dump(data, f, indent=1, ensure_ascii=False)
            f.write("\n")


if __name__ == "__main__":
    main()
