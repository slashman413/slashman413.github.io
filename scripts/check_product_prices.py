#!/usr/bin/env python3
"""Fail when a page states a product price that differs from Gumroad.

Two checks:
  1. data/products.yaml  vs the live Gumroad catalogue (needs GUMROAD_TOKEN;
     skipped with a notice when the token is absent, e.g. on fork PRs).
  2. every price printed next to a product name in content/, static/llms.txt and
     static/saas/ vs data/products.yaml.

Usage:
  python3 scripts/check_product_prices.py            # report, exit 1 on mismatch
  python3 scripts/check_product_prices.py --offline  # skip the Gumroad call
"""
import glob
import json
import os
import re
import sys
import urllib.parse
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# Names a product goes by on the site, plus prices that are legitimately
# different from the list price (live coupon, past flash sale, add-on tier).
RULES = {
    "ai-prompt-library": (r"AI Prompt Library|AI 提示詞庫|AI 提示词库|/l/diwoc", {"19.99", "0"}),
    "etf-dashboard": (r"ETF Dashboard|/l/etf-dashboard", set()),
    "cowork-pro": (r"Cowork Pro|/l/cqruyc|/l/xfhfps|/l/cowork-pro", set()),
    "ai-course": (r"Traditional-Chinese AI Course|AI Practical Course|/l/vzalgb", set()),
    "ship-with-ai": (r"Ship With AI|/l/mgtpcn", set()),
    "dgx-spark-kit": (
        r"DGX Spark (?:LLM )?(?:Deployment )?Kit|DGX Spark (?:LLM )?部署套件|DGX Spark Dual-Model Kit|/l/bppdqp",
        {"390"},
    ),
    "ai-dev-stack": (r"AI Developer Stack(?: Bundle)?|Everything Bundle|/l/everything-bundle|/l/nulyms", {"15"}),
    "ai-workflow-builder": (r"AI Workflow Builder|/l/amwkf|/l/ai-workflow-builder", {"0", "8"}),
    "saas-starter": (r"SaaS Starter(?: Kit)?|/l/kuvajr", {"0"}),
}
# Coupon prices count only when the coupon is named on the same line.
COUPONS = {"49": "GB10EARLY", "47": "NEWYEAR40"}
ALIAS = re.compile("|".join(f"(?P<p{i}>{rx})" for i, (rx, _) in enumerate(RULES.values())))
SLUGS = list(RULES)
# A list price: not a range ($19–$99), not "$2,500", not "$800+", not inside code.
PRICE = re.compile(r"(?<![\w–-])\$(\d{1,3}(?:\.\d{2})?)(?![\d,+]|\.\d|\s?[–-]\s?\$?\d)")
BEFORE, AFTER = 70, 12


def load_products(path=None):
    """Tiny reader for data/products.yaml (flat list of scalars) — no PyYAML in CI."""
    items, cur = [], None
    for line in open(path or os.path.join(ROOT, "data/products.yaml"), encoding="utf-8"):
        m = re.match(r"^(- |  )(\w+):\s*(.*?)\s*$", line)
        if not m:
            continue
        if m.group(1) == "- ":
            cur = {}
            items.append(cur)
        if cur is not None:
            cur[m.group(2)] = m.group(3).strip("\"'")
    return {p["slug"]: p for p in items}


def strip_tracking(line):
    return re.sub(r"\?utm_[^)\s\"'>]*", "", line)


def find_prices(line):
    """Yield (slug, price, start, end) for each price tied to a product name in `line`."""
    names = [(m.start(), m.end(), SLUGS[int(m.lastgroup[1:])]) for m in ALIAS.finditer(line)]
    for m in PRICE.finditer(line):
        prev = [n for n in names if n[1] <= m.start() and m.start() - n[1] <= BEFORE]
        nxt = [n for n in names if n[0] >= m.end() and n[0] - m.end() <= AFTER]
        owner = prev[-1] if prev else (nxt[0] if nxt else None)
        if owner:
            yield owner[2], m.group(1), m.start(1), m.end(1)


def page_files():
    pats = ["content/**/*.md", "static/llms.txt", "static/saas/index.html"]
    out = []
    for p in pats:
        out += glob.glob(os.path.join(ROOT, p), recursive=True)
    return sorted(f for f in out if "/content/news/" not in f)


def check_pages(products):
    bad = []
    for f in page_files():
        for n, raw in enumerate(open(f, encoding="utf-8"), 1):
            line = strip_tracking(raw)
            for slug, price, s, e in find_prices(line):
                want = products[slug]["price"]
                coupon = COUPONS.get(price)
                if price != want and price not in RULES[slug][1] and not (coupon and coupon in line):
                    bad.append(f"{os.path.relpath(f, ROOT)}:{n}: {slug} shown at ${price}, list price is ${want}"
                               f"  …{line[max(0, s - 50):e + 30].strip()}…")
            if re.search(r"Cowork Pro", line) and re.search(r"\$19 (?:one-time|一次|pago único|買い切り)", line):
                bad.append(f"{os.path.relpath(f, ROOT)}:{n}: Cowork Pro is a monthly subscription, not one-time")
    return bad


# The AI Prompt Library holds 95+ prompts. Older posts said 300+, 500+ or 5000+.
_PROMPT = r"(?=[^\n]{0,60}?(?:prompt|提示|プロンプト))"
PROMPT_COUNT = re.compile(
    r"(?<![\d$,.])(?:300|500|5,?000)(?:(?=\s?\+)|(?=\s?(?:以上|多|餘|余)))" + _PROMPT
    + r"|(?:(?<=más de )|(?<=over )|(?<=more than )|(?<=超過 )|(?<=超过 ))(?:300|500|5,?000)\b" + _PROMPT,
    re.I)


def check_prompt_counts():
    bad = []
    extra = ["content/*.json", "static/**/*.md"]
    for f in page_files() + [x for p in extra for x in glob.glob(os.path.join(ROOT, p), recursive=True)]:
        text = open(f, encoding="utf-8").read()
        for m in PROMPT_COUNT.finditer(text):
            bad.append(f"{os.path.relpath(f, ROOT)}:{text.count(chr(10), 0, m.start()) + 1}: "
                       f"says {m.group(0)} prompts, the AI Prompt Library has 95+")
    return bad


def fetch_gumroad(token):
    out, key = {}, None
    while True:
        url = "https://api.gumroad.com/v2/products?access_token=" + urllib.parse.quote(token)
        if key:
            url += "&page_key=" + urllib.parse.quote(key)
        d = json.load(urllib.request.urlopen(url, timeout=30))
        for p in d["products"]:
            out[p["short_url"].rstrip("/").split("/")[-1]] = p
        key = d.get("next_page_key")
        if not key:
            return out


def gumroad_price(g):
    """List price in dollars. Memberships report price 0; the real one sits on the tier."""
    cents = g["price"]
    if g.get("is_tiered_membership"):
        opts = [o for v in g["variants"] for o in v["options"]]
        cents = min(o["recurrence_prices"][g["subscription_duration"]]["price_cents"] for o in opts)
    return f"{cents / 100:.2f}".removesuffix(".00")


# Short links on the site that differ from the product's custom permalink.
PERMALINK = {"amwkf": "ai-workflow-builder", "mgtpcn": "ship-with-ai"}


def check_gumroad(products, live):
    bad = []
    for slug, p in products.items():
        link = re.search(r"/l/([\w-]+)", p["buy"]).group(1)
        g = live.get(link) or live.get(PERMALINK.get(link, ""))
        if not g:
            bad.append(f"data/products.yaml: {slug}: /l/{link} is not in the Gumroad catalogue")
            continue
        if not g["published"]:
            bad.append(f"data/products.yaml: {slug}: /l/{link} is unpublished on Gumroad")
        want = gumroad_price(g)
        if p["price"] != want:
            bad.append(f"data/products.yaml: {slug}: ${p['price']} but Gumroad charges ${want}")
        monthly = g.get("subscription_duration") == "monthly"
        if monthly != (p.get("period") == "month"):
            bad.append(f"data/products.yaml: {slug}: `period` does not match Gumroad billing "
                       f"({g.get('subscription_duration') or 'one-time'})")
    return bad


def main():
    products = load_products()
    missing = set(RULES) ^ set(products)
    if missing:
        sys.exit(f"RULES and data/products.yaml disagree on: {sorted(missing)}")
    bad = check_pages(products) + check_prompt_counts()
    token = os.environ.get("GUMROAD_TOKEN", "").strip()
    if "--offline" in sys.argv or not token:
        print("note: GUMROAD_TOKEN not set or --offline — live Gumroad comparison skipped")
    else:
        bad += check_gumroad(products, fetch_gumroad(token))
    for b in bad:
        print(f"::error::{b}" if os.environ.get("GITHUB_ACTIONS") else b)
    print(f"{len(page_files())} pages checked, {len(bad)} mismatch(es)")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
