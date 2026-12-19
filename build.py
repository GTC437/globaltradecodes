#!/usr/bin/env python3
"""
Global Trade Codes static site generator.

Downloads open data (HS codes, bank/SWIFT/routing codes, ECB reference FX rates),
falls back to the last committed snapshot in data/cache/ if a download fails,
and writes a complete static site into ./dist.

Run:  python build.py
"""
import csv
import io
import json
import re
import sys
import time
import unicodedata
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

import requests
from jinja2 import Environment, FileSystemLoader, select_autoescape

import config as C
from legal_content import legal_pages

ROOT = Path(__file__).parent
DIST = ROOT / "dist"
CACHE = ROOT / "data" / "cache"
NOW = datetime.now(timezone.utc)
TODAY = NOW.strftime("%Y-%m-%d")
UA = "GlobalTradeCodesBuilder/1.0 (+https://github.com)"
LEVEL_NAME = {2: "Chapter", 4: "Heading", 6: "Subheading"}

sitemap = []  # (path, changefreq, priority)


def log(msg):
    print(f"[build] {msg}", flush=True)


# ------------------------------------------------------------------ helpers
def slugify(s, limit=70):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return s[:limit].strip("-")


def short(s, n):
    s = " ".join(s.split())
    return s if len(s) <= n else s[: n - 1].rsplit(" ", 1)[0].rstrip(",;:- ") + "…"


def fmt_hs(code):
    return f"{code[:4]}.{code[4:]}" if len(code) == 6 else code


def fetch_text(urls, cache_name):
    """Try each URL (with retries). On total failure return the cached snapshot, else None."""
    cache = CACHE / cache_name
    for url in urls:
        for attempt in range(C.FETCH_RETRIES):
            try:
                r = requests.get(url, timeout=60, headers={"User-Agent": UA})
                r.raise_for_status()
                text = r.content.decode("utf-8-sig", errors="replace")
                CACHE.mkdir(parents=True, exist_ok=True)
                cache.write_text(text, encoding="utf-8")
                log(f"downloaded {url} ({len(text):,} chars)")
                return text
            except requests.RequestException as exc:
                log(f"download failed ({attempt + 1}/{C.FETCH_RETRIES}) {url}: {exc}")
                time.sleep(2 ** attempt)
    if cache.exists():
        log(f"using cached snapshot {cache_name}")
        return cache.read_text(encoding="utf-8")
    return None


def write(rel_path, content):
    p = DIST / rel_path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


def clean_url(rel_html):
    """Cloudflare Pages serves /x.html as /x - we publish the extension-less URL everywhere."""
    if rel_html == "index.html":
        return "/"
    return "/" + rel_html[:-5] if rel_html.endswith(".html") else "/" + rel_html


# ---------------------------------------------------------------- HS codes
def load_hs():
    text = fetch_text([C.HS_URL], "hs.csv")
    if not text:
        sys.exit("FATAL: HS dataset unavailable and no cached copy exists.")
    rows = {}
    for r in csv.DictReader(io.StringIO(text)):
        code = (r.get("hscode") or "").strip()
        desc = " ".join((r.get("description") or "").split())
        if code.isdigit() and len(code) in (2, 4, 6) and desc:
            rows[code] = {"code": code, "desc": desc, "level": len(code),
                          "section": (r.get("section") or "").strip()}
    log(f"HS codes loaded: {len(rows):,}")
    return filter_hs(rows)


def filter_hs(rows):
    """Drop excluded codes (config.EXCLUDE_*). Prefix rule first, then the 6-digit keyword rule."""
    prefixes = tuple(C.EXCLUDE_HS_PREFIXES)
    kw = re.compile(r"\b(?:" + "|".join(re.escape(k) for k in C.EXCLUDE_HS_KEYWORDS) + ")", re.I) if C.EXCLUDE_HS_KEYWORDS else None
    kept, by_prefix, by_kw = {}, defaultdict(int), []
    for code, r in rows.items():
        hit = next((p for p in prefixes if code.startswith(p)), None)
        if code in C.KEEP_HS_CODES:
            kept[code] = r
        elif hit:
            by_prefix[hit] += 1
        elif kw and r["level"] == 6 and kw.search(r["desc"]):
            by_kw.append(code)
        else:
            kept[code] = r
    log("excluded by prefix: " + (", ".join(f"{p}={n}" for p, n in sorted(by_prefix.items())) or "none"))
    log("excluded by keyword (6-digit only): " + (", ".join(f"{c} ({rows[c]['desc'][:40]})" for c in by_kw) or "none"))
    log(f"HS codes after exclusions: {len(kept):,} (removed {len(rows) - len(kept):,})")
    return kept


# ------------------------------------------------------------------- banks
ALIASES = {
    "name": ["bank_name", "bank", "name", "institution", "institution_name", "customer name", "bank name"],
    "swift": ["swift_bic", "swift", "swift_code", "bic", "bic_code", "swift/bic", "swift code"],
    "routing": ["routing_number", "routing", "aba", "aba_number", "rtn", "routing number", "number"],
    "city": ["city", "town"],
    "state": ["state", "region", "state_code", "province"],
    "country": ["country", "country_name", "country_code"],
    "address": ["address", "street", "street_address"],
}
SWIFT_RE = re.compile(r"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$")
NAME_TO_CC = {v.lower(): k for k, v in C.COUNTRY_NAMES.items()}


def aba_ok(n):
    if not (n.isdigit() and len(n) == 9):
        return False
    d = list(map(int, n))
    return (3 * (d[0] + d[3] + d[6]) + 7 * (d[1] + d[4] + d[7]) + (d[2] + d[5] + d[8])) % 10 == 0


def blank(**kw):
    rec = {"name": "", "swift": "", "routing": "", "city": "", "state": "", "country": "",
           "address": "", "national": [], "primary": True}
    rec.update(kw)
    return rec


def parse_csv_banks(text):
    """Generic CSV -> records. Column names are matched through ALIASES (case-insensitive)."""
    out = []
    for raw in csv.DictReader(io.StringIO(text)):
        row = {(k or "").strip().lower(): (v or "").strip() for k, v in raw.items() if k}

        def pick(key):
            return next((row[a] for a in ALIASES[key] if row.get(a)), "")

        out.append(blank(name=pick("name"), swift=pick("swift"), routing=pick("routing"), city=pick("city"),
                         state=pick("state"), country=pick("country"), address=pick("address")))
    return out


def csv_bank_records():
    recs = []
    for n, url in enumerate(C.BANK_CSV_URLS, 1):
        text = fetch_text([url], f"banks_{n}.csv")
        if text:
            part = parse_csv_banks(text)
            log(f"CSV source {n}: {len(part):,} rows")
            recs += part
        else:
            log(f"CSV source {n} unavailable: {url}")
    return recs


def _iter_registry_records(node):
    """Yield every dict that looks like a bank record, whatever the JSON nesting is."""
    if isinstance(node, list):
        for x in node:
            yield from _iter_registry_records(x)
    elif isinstance(node, dict):
        if "bic" in node or "bank_code" in node:
            yield node
        else:
            for x in node.values():
                yield from _iter_registry_records(x)


def schwifty_records():
    """Bank registries bundled with the MIT-licensed `schwifty` package (built from national
    central-bank / GLEIF publications). Read straight from the installed package's JSON files."""
    try:
        import schwifty
    except ImportError:
        log("schwifty not installed -> skipping national registries (pip install schwifty)")
        return []
    reg_dir = Path(schwifty.__file__).parent / "bank_registry"
    if not reg_dir.is_dir():
        log(f"schwifty registry folder not found at {reg_dir}")
        return []
    total = 0
    out = []
    for cc in C.SCHWIFTY_COUNTRIES:
        per_bic = {}
        for kind in ("generated", "manual"):
            f = reg_dir / f"{kind}_{cc.lower()}.json"
            if not f.exists():
                continue
            try:
                data = json.loads(f.read_text(encoding="utf-8"))
            except ValueError:
                log(f"unreadable registry file {f.name}")
                continue
            for r in _iter_registry_records(data):
                bic = re.sub(r"\s", "", str(r.get("bic") or "")).upper()
                name = str(r.get("name") or r.get("short_name") or "").strip()
                if not bic or not name or bic[4:6] != cc.upper():
                    continue
                if r.get("closed") or r.get("retired") or r.get("active") is False or r.get("is_active") is False:
                    continue
                key = bic[:8]
                code = str(r.get("bank_code") or "").strip()
                rec = per_bic.get(key)
                if rec is None:
                    per_bic[key] = rec = blank(name=name, swift=bic, country=cc.upper(), primary=bool(r.get("primary", True)),
                                               city=str(r.get("city") or r.get("place") or "").strip())
                elif r.get("primary") and not rec["primary"]:
                    rec.update(name=name, swift=bic, primary=True)
                if code and code not in rec["national"] and len(rec["national"]) < 6:
                    rec["national"].append(code)
        out += list(per_bic.values())
        total += len(per_bic)
    log(f"schwifty registries: {total:,} institutions across {len(C.SCHWIFTY_COUNTRIES)} configured countries")
    if total == 0:
        files = sorted(p.name for p in reg_dir.glob("*.json"))[:8]
        log(f"WARNING: no usable records. Files found: {files}. Open one and compare its keys with "
            f"'bic', 'name', 'bank_code' in schwifty_records() in build.py.")
    return out


def country_code(country, swift, routing):
    if swift:
        return swift[4:6]
    if len(country) == 2:
        return country.upper()
    if country.lower() in NAME_TO_CC:
        return NAME_TO_CC[country.lower()]
    return "US" if routing else "ZZ"


def normalise(rec):
    name = " ".join(rec["name"].split())
    swift = re.sub(r"\s", "", rec["swift"]).upper()
    if swift and not SWIFT_RE.match(swift):
        swift = ""
    routing = re.sub(r"\D", "", rec["routing"])
    routing = routing.zfill(9) if routing else ""
    if routing and not aba_ok(routing):
        routing = ""
    if not name or not (swift or routing):
        return None
    cc = country_code(rec["country"], swift, routing)
    out = dict(rec, name=name, swift=swift, routing=routing, cc=cc)
    out["country"] = C.COUNTRY_NAMES.get(cc, rec["country"] if len(rec["country"]) > 2 else cc)
    return out


def select_banks(banks, limit):
    """De-duplicate, apply the per-country cap and the global page budget, then assign unique slugs."""
    seen, seen_swift_with_routing, by_cc = set(), set(), defaultdict(list)
    for b in banks:
        if b["routing"]:
            key = ("r", b["routing"])
            if b["swift"]:
                seen_swift_with_routing.add(b["swift"])
        else:
            if b["swift"] in seen_swift_with_routing:
                continue
            key = ("s", b["swift"])
        if key in seen:
            continue
        seen.add(key)
        by_cc[b["cc"]].append(b)
    order = [c for c in C.BANK_COUNTRY_PRIORITY if c in by_cc] + sorted(c for c in by_cc if c not in C.BANK_COUNTRY_PRIORITY)
    chosen, used = [], set()
    for cc in order:
        rows = sorted(by_cc[cc], key=lambda x: not x["primary"])[: C.BANK_MAX_PER_COUNTRY]
        rows = rows[: max(0, limit - len(chosen))]
        for b in rows:
            slug = slugify(f"{b['name']} {b['city']}", 60) + "-" + (b["swift"].lower() or b["routing"])
            base, n = slug, 2
            while slug in used:
                slug, n = f"{base}-{n}", n + 1
            used.add(slug)
            chosen.append(dict(b, slug=slug))
    log("banks per country: " + ", ".join(f"{c}={sum(1 for b in chosen if b['cc'] == c)}" for c in order[:12]))
    return chosen


def load_banks(limit):
    records = [normalise(r) for r in csv_bank_records() + schwifty_records()]
    banks = [b for b in records if b]
    seed = [b for b in (normalise(r) for r in parse_csv_banks((ROOT / "data" / "banks_seed.csv").read_text("utf-8"))) if b]
    if not banks:
        log("no external bank data available -> falling back to the 8 seed banks in data/banks_seed.csv")
        banks = seed
    elif C.ALWAYS_INCLUDE_SEED:
        banks += seed
    chosen = select_banks(banks, limit)
    log(f"bank pages: {len(chosen):,} (of {len(banks):,} candidates, budget {limit:,})")
    return chosen


# ------------------------------------------------------------------- rates
def load_rates():
    text = fetch_text(C.RATES_URLS, "rates.json")
    empty = {"base": "EUR", "date": None, "rates": {}}
    if not text:
        return empty
    try:
        d = json.loads(text)
        return {"base": d.get("base", "EUR"), "date": d.get("date"), "rates": d.get("rates", {})}
    except ValueError:
        return empty


# --------------------------------------------------------------- rendering
def make_env(rates):
    env = Environment(loader=FileSystemLoader(ROOT / "templates"),
                      autoescape=select_autoescape(["html"]), trim_blocks=True, lstrip_blocks=True)
    ticker = [(c, rates["rates"][c]) for c in C.TICKER_CURRENCIES if c in rates["rates"]]
    env.globals.update(
        site_name=C.SITE_NAME, tagline=C.SITE_TAGLINE, site_url=C.SITE_URL, today=TODAY,
        year=NOW.year, contact_email=C.CONTACT_EMAIL, rates=rates, ticker=ticker,
        ad_head=C.AD_HEAD_SCRIPT, ad_top=C.AD_TOP, ad_in_content=C.AD_IN_CONTENT,
        ad_sidebar=C.AD_SIDEBAR, show_placeholders=C.SHOW_AD_PLACEHOLDERS, fmt_hs=fmt_hs,
    )
    return env


def emit(env, tpl, rel_path, changefreq="monthly", priority="0.5", in_sitemap=True, **ctx):
    url = clean_url(rel_path)
    ctx.setdefault("canonical", C.SITE_URL + (url if url != "/" else "/"))
    write(rel_path, env.get_template(tpl).render(**ctx))
    if in_sitemap:
        sitemap.append((url, changefreq, priority))


def crumbs_ld(items):
    return {"@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": i + 1, "name": n, "item": C.SITE_URL + u}
        for i, (n, u) in enumerate(items)]}


def window(seq, item, size):
    """Up to `size` neighbours around `item` in seq (item itself excluded)."""
    try:
        i = next(k for k, x in enumerate(seq) if x["code"] == item["code"])
    except StopIteration:
        return seq[:size]
    lo = max(0, min(i - size // 2, len(seq) - size - 1))
    return [x for x in seq[lo: lo + size + 1] if x["code"] != item["code"]][:size]


def build_hs_pages(env, hs):
    kids = defaultdict(list)
    by_level = defaultdict(list)
    for code in sorted(hs):
        r = hs[code]
        by_level[r["level"]].append(r)
        kids[code[:-2] if r["level"] > 2 else ""].append(r)

    for code in sorted(hs):
        r = hs[code]
        lvl = r["level"]
        parent = hs.get(code[:-2]) if lvl > 2 else None
        chapter = hs.get(code[:2])
        heading = hs.get(code[:4]) if lvl >= 4 else None
        same_level = by_level[lvl]
        i = same_level.index(r)
        prev_c = same_level[i - 1] if i > 0 else None
        next_c = same_level[i + 1] if i < len(same_level) - 1 else None
        siblings = window(kids[code[:-2] if lvl > 2 else ""], r, 12)
        children = kids.get(code, [])

        trail = [("Home", "/"), ("HS codes", "/hs-codes")]
        if chapter and lvl > 2:
            trail.append((f"Chapter {chapter['code']}", f"/hs-code/{chapter['code']}"))
        if heading and lvl > 4:
            trail.append((f"Heading {heading['code']}", f"/hs-code/{heading['code']}"))
        trail.append((fmt_hs(code), f"/hs-code/{code}"))

        title = f"HS Code {fmt_hs(code)}: {short(r['desc'], 52)} | {C.SITE_NAME}"
        desc = short(f"HS code {fmt_hs(code)}: {r['desc']}. Harmonized System {LEVEL_NAME[lvl].lower()}"
                     f"{' in Chapter ' + chapter['code'] if chapter and lvl > 2 else ''}. "
                     f"See the parent heading, sub-codes and related tariff codes.", 158)
        ld = {"@context": "https://schema.org", "@graph": [
            {"@type": "DefinedTerm", "name": f"HS {fmt_hs(code)}", "termCode": code,
             "description": r["desc"],
             "inDefinedTermSet": {"@type": "DefinedTermSet", "name": "Harmonized System (HS) Nomenclature",
                                  "url": C.SITE_URL + "/hs-codes"}},
            crumbs_ld(trail)]}
        emit(env, "hs.html", f"hs-code/{code}.html", "monthly", "0.7" if lvl == 6 else "0.6",
             title=title, description=desc, ld=ld, r=r, level_name=LEVEL_NAME[lvl], parent=parent,
             chapter=chapter, heading=heading, children=children[:60], n_children=len(children),
             siblings=siblings, prev_c=prev_c, next_c=next_c, trail=trail, section=r["section"])
    return kids, by_level


def build_bank_pages(env, banks):
    by_country = defaultdict(list)
    for b in banks:
        by_country[b["country"]].append(b)
    for b in banks:
        related = [x for x in by_country[b["country"]] if x["slug"] != b["slug"]]
        same_city = [x for x in related if b["city"] and x["city"] == b["city"]]
        related = (same_city + [x for x in related if x not in same_city])[:12]
        label = b["swift"] or b["routing"]
        kind = "SWIFT/BIC code" if b["swift"] else "routing number"
        loc = ", ".join(p for p in (b["city"], b["state"], b["country"]) if p)
        title = f"{short(b['name'], 40)} {'SWIFT/BIC' if b['swift'] else 'Routing Number'} {label} | {C.SITE_NAME}"
        desc = short(f"{b['name']} {kind} {label}"
                     f"{' and ABA routing number ' + b['routing'] if b['swift'] and b['routing'] else ''}"
                     f"{' - ' + loc if loc else ''}. Copy the code and check the details before sending money.", 158)
        trail = [("Home", "/"), ("Bank codes", "/banks"), (b["country"], f"/banks/{slugify(b['country'])}"),
                 (b["name"], f"/bank/{b['slug']}")]
        ident = []
        if b["swift"]:
            ident.append({"@type": "PropertyValue", "name": "SWIFT/BIC", "value": b["swift"]})
        if b["routing"]:
            ident.append({"@type": "PropertyValue", "name": "ABA routing number", "value": b["routing"]})
        for code in b.get("national", []):
            ident.append({"@type": "PropertyValue", "name": "National bank code", "value": code})
        org = {"@type": "BankOrCreditUnion", "name": b["name"], "identifier": ident,
               "address": {"@type": "PostalAddress", "addressLocality": b["city"],
                           "addressRegion": b["state"], "addressCountry": b["country"],
                           "streetAddress": b["address"]}}
        ld = {"@context": "https://schema.org", "@graph": [org, crumbs_ld(trail)]}
        swift_parts = None
        if b["swift"]:
            s = b["swift"]
            swift_parts = {"bank": s[:4], "country": s[4:6], "location": s[6:8], "branch": s[8:11] or "XXX (head office)"}
        emit(env, "bank.html", f"bank/{b['slug']}.html", "monthly", "0.6", title=title, description=desc,
             ld=ld, b=b, related=related, trail=trail, swift_parts=swift_parts, loc=loc)
    return by_country


def build_listings(env, hs, by_level, by_country, banks):
    chapters = by_level[2]
    emit(env, "listing.html", "hs-codes.html", "weekly", "0.8",
         title=f"HS Code List: All {len(chapters)} Harmonized System Chapters | {C.SITE_NAME}",
         description="Browse the Harmonized System (HS) tariff nomenclature by chapter, heading and subheading.",
         h1="Harmonized System chapters", intro="Pick a chapter to see its headings and 6-digit subheadings.",
         items=[(f"Chapter {c['code']}", c["desc"], f"/hs-code/{c['code']}") for c in chapters],
         trail=[("Home", "/"), ("HS codes", "/hs-codes")], pager=None, ld=None)
    countries = sorted(by_country.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    emit(env, "listing.html", "banks.html", "weekly", "0.8",
         title=f"Bank SWIFT/BIC & Routing Codes by Country | {C.SITE_NAME}",
         description=f"Find SWIFT/BIC codes and routing numbers for {len(banks):,} banks in {len(countries)} countries.",
         h1="Bank codes by country", intro="Choose a country to list its banks.",
         items=[(c, f"{len(v):,} banks", f"/banks/{slugify(c)}") for c, v in countries],
         trail=[("Home", "/"), ("Bank codes", "/banks")], pager=None, ld=None)
    for c, v in by_country.items():
        v = sorted(v, key=lambda b: b["name"].lower())
        pages = [v[i: i + C.BANKS_PER_LIST_PAGE] for i in range(0, len(v), C.BANKS_PER_LIST_PAGE)] or [[]]
        base = f"banks/{slugify(c)}"
        for n, chunk in enumerate(pages, 1):
            rel = f"{base}.html" if n == 1 else f"{base}-{n}.html"
            pager = {"prev": (f"/{base}" if n == 2 else f"/{base}-{n - 1}") if n > 1 else None,
                     "next": f"/{base}-{n + 1}" if n < len(pages) else None, "n": n, "total": len(pages)}
            emit(env, "listing.html", rel, "weekly", "0.5",
                 title=f"{c} Bank SWIFT/BIC & Routing Codes{'' if n == 1 else f' (page {n})'} | {C.SITE_NAME}",
                 description=f"SWIFT/BIC codes and routing numbers for banks in {c}.",
                 h1=f"Banks in {c}", intro=f"{len(v):,} bank entries.",
                 items=[(b["name"], " · ".join(x for x in (b["swift"], b["routing"], b["city"]) if x),
                         f"/bank/{b['slug']}") for b in chunk],
                 trail=[("Home", "/"), ("Bank codes", "/banks"), (c, f"/banks/{slugify(c)}")],
                 pager=pager, ld=None)


def build_search_index(hs, banks):
    idx = [["h", fmt_hs(r["code"]), r["desc"], f"/hs-code/{r['code']}"] for r in sorted(hs.values(), key=lambda x: x["code"])]
    for b in banks:
        idx.append(["b", b["name"], " · ".join(x for x in (b["swift"], b["routing"], b["city"], b["country"]) if x),
                    f"/bank/{b['slug']}"])
    write("search-index.json", json.dumps(idx, ensure_ascii=False, separators=(",", ":")))


def build_home(env, hs, banks, by_level, by_country):
    emit(env, "index.html", "index.html", "daily", "1.0",
         title=f"{C.SITE_NAME}: HS Codes, SWIFT/BIC & Routing Numbers, Exchange Rates",
         description=short(f"Search {len(hs):,} HS tariff codes and {len(banks):,} bank codes, check daily ECB reference "
                           f"exchange rates and validate any IBAN. Updated {TODAY}.", 158),
         ld={"@context": "https://schema.org", "@type": "WebSite", "name": C.SITE_NAME, "url": C.SITE_URL + "/"},
         chapters=by_level[2], n_hs=len(hs), n_banks=len(banks), n_countries=len(by_country))


def build_static():
    for slug, (title, desc, body) in legal_pages(C.SITE_NAME, C.SITE_URL, C.CONTACT_EMAIL).items():
        yield slug, title, desc, body


def main():
    started = time.time()
    if DIST.exists():
        import shutil
        shutil.rmtree(DIST)
    DIST.mkdir(parents=True)

    hs = load_hs()
    # File budget: HS pages are fixed; whatever is left (minus a reserve for hubs/legal/etc.) can go to banks.
    bank_limit = max(0, min(C.MAX_BANK_PAGES, C.MAX_FILES - len(hs) - C.RESERVED_FILES))
    banks = load_banks(bank_limit)
    rates = load_rates()
    env = make_env(rates)

    _, by_level = build_hs_pages(env, hs)
    by_country = build_bank_pages(env, banks)
    build_listings(env, hs, by_level, by_country, banks)
    build_home(env, hs, banks, by_level, by_country)
    for slug, title, desc, body in build_static():
        emit(env, "legal.html", f"{slug}.html", "yearly", "0.3", title=f"{title} | {C.SITE_NAME}",
             description=desc, h1=title, body=body, ld=None)
    emit(env, "legal.html", "404.html", in_sitemap=False, title=f"Page not found | {C.SITE_NAME}",
         description="Page not found.", h1="Page not found",
         body='<p>That page does not exist. Try the search box above or <a href="/">go to the homepage</a>.</p>',
         ld=None, canonical=C.SITE_URL + "/")
    build_search_index(hs, banks)

    # sitemap.xml / robots.txt / _headers
    def lastmod(cf):
        # With LASTMOD_ALL_TODAY=False only the pages whose content really changes get a lastmod.
        return f"<lastmod>{TODAY}</lastmod>" if (C.LASTMOD_ALL_TODAY or cf in ("daily", "weekly")) else ""

    urls = "".join(
        f"<url><loc>{xml_escape(C.SITE_URL + u)}</loc>{lastmod(cf)}"
        f"<changefreq>{cf}</changefreq><priority>{pr}</priority></url>\n" for u, cf, pr in sitemap)
    write("sitemap.xml", '<?xml version="1.0" encoding="UTF-8"?>\n'
                         '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n' + urls + "</urlset>\n")
    write("robots.txt", f"User-agent: *\nAllow: /\n\nSitemap: {C.SITE_URL}/sitemap.xml\n")
    write("_headers", "/search-index.json\n  Cache-Control: public, max-age=3600\n"
                      "/*\n  X-Content-Type-Options: nosniff\n  Referrer-Policy: strict-origin-when-cross-origin\n")

    n_files = sum(1 for p in DIST.rglob("*") if p.is_file())
    log(f"done: {n_files:,} files, {len(sitemap):,} sitemap URLs in {time.time() - started:.1f}s")
    if n_files > C.MAX_FILES:
        sys.exit(f"FATAL: {n_files:,} files exceeds Cloudflare Pages limit; lower MAX_BANK_PAGES in config.py")


if __name__ == "__main__":
    main()
