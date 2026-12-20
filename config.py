"""
Global Trade Codes - single place for every setting you will ever need to edit.
Environment variables override the defaults (handy for GitHub Actions).
"""
import os

SITE_NAME = "Global Trade Codes"
SITE_TAGLINE = "HS tariff codes, bank codes and exchange rates, refreshed daily"
# IMPORTANT: set this to your final domain (no trailing slash). Used for canonical URLs + sitemap.
SITE_URL = os.getenv("SITE_URL", "https://globaltradecodes.pages.dev").rstrip("/")
CONTACT_EMAIL = os.getenv("CONTACT_EMAIL", "contact@example.com")

# ---------------------------------------------------------------- DATA SOURCES
HS_URL = ("https://raw.githubusercontent.com/datasets/harmonized-system/"
          "master/data/harmonized-system.csv")

# ---- Bank / SWIFT / routing data -------------------------------------------------
# Source 1 (automatic): bank registries bundled in the MIT-licensed `schwifty` package
#   (github.com/mdomke/schwifty, installed through requirements.txt). They are compiled from national
#   central-bank / GLEIF publications and give name + BIC (+ national bank code) per institution.
#   Only these countries are read (EU/EEA + UK + CH). Remove codes to shrink the site.
SCHWIFTY_COUNTRIES = [
    "DE", "FR", "GB", "IT", "ES", "NL", "BE", "AT", "IE", "PT", "LU", "FI", "SE", "DK", "PL", "CZ",
    "SK", "HU", "SI", "HR", "RO", "BG", "GR", "CY", "MT", "EE", "LV", "LT", "NO", "IS", "LI", "CH",
]

# Source 2 (optional): your own CSV files, e.g. US / Canada. Comma-separated URLs in the repo
# variable BANKS_CSV_URL (or edit the list). Columns are matched by name: bank/name, swift/bic,
# routing/aba/number, city, state, country, address. Empty by default - see README before enabling.
# Check the licence of any dataset first. The Federal Reserve's E-Payments Routing Directory terms,
# for example, prohibit using its information for commercial gain.
BANK_CSV_URLS = [u.strip() for u in os.getenv("BANKS_CSV_URL", "").replace("\n", ",").split(",") if u.strip()]

# Fallback: the 8 sample banks in data/banks_seed.csv are used when NO external bank data loads.
# Set True to always add them on top of the external data.
ALWAYS_INCLUDE_SEED = False

# Countries listed first when the page budget forces a cut (ISO codes).
BANK_COUNTRY_PRIORITY = ["US", "CA", "GB", "DE", "FR", "IT", "ES", "NL", "BE", "AT", "IE", "CH", "PT", "PL", "SE"]
BANK_MAX_PER_COUNTRY = 1500      # keeps one country from eating the whole budget

COUNTRY_NAMES = {
    "US": "United States", "CA": "Canada", "GB": "United Kingdom", "DE": "Germany", "FR": "France",
    "IT": "Italy", "ES": "Spain", "NL": "Netherlands", "BE": "Belgium", "AT": "Austria", "IE": "Ireland",
    "PT": "Portugal", "LU": "Luxembourg", "FI": "Finland", "SE": "Sweden", "DK": "Denmark", "PL": "Poland",
    "CZ": "Czech Republic", "SK": "Slovakia", "HU": "Hungary", "SI": "Slovenia", "HR": "Croatia",
    "RO": "Romania", "BG": "Bulgaria", "GR": "Greece", "CY": "Cyprus", "MT": "Malta", "EE": "Estonia",
    "LV": "Latvia", "LT": "Lithuania", "NO": "Norway", "IS": "Iceland", "LI": "Liechtenstein",
    "CH": "Switzerland", "AU": "Australia", "JP": "Japan", "CN": "China", "IN": "India", "SG": "Singapore",
    "HK": "Hong Kong", "MX": "Mexico", "BR": "Brazil", "ZA": "South Africa", "AE": "United Arab Emirates",
}

RATES_URLS = [
    "https://api.frankfurter.dev/v1/latest?base=EUR",
    "https://api.frankfurter.app/latest?from=EUR",
]
TICKER_CURRENCIES = ["USD", "GBP", "JPY", "CHF", "CAD", "AUD", "CNY", "INR", "BRL", "MXN", "SGD", "ZAR"]

# ------------------------------------------------------------ CONTENT EXCLUSIONS
# HS codes that are never generated (ad networks restrict these categories, and some are export-controlled).
# A prefix removes that code AND everything below it, so chapter pages disappear along with their codes.
EXCLUDE_HS_PREFIXES = [
    # Alcohol (2201 water, 2202 soft drinks and 2209 vinegar stay)
    "2203", "2204", "2205", "2206", "2207", "2208",
    # Tobacco: all of Chapter 24
    "24",
    # Gambling machines
    "950430",
    # Explosives, pyrotechnics, matches (Ch. 36) and arms and ammunition (Ch. 93)
    "36", "93",
    # Radioactive materials, and vegetable alkaloids/narcotics (note: 2939 also covers caffeine and quinine)
    "2844", "2939",
    # Controlled plants: coca leaf, poppy straw, ephedra
    "121130", "121140", "121150",
    # Military: armoured fighting vehicles and tanks, warships
    "8710", "890610",
]
# Keyword rule: a 6-digit subheading whose description contains one of these word-starts is removed.
# It is applied to 6-digit subheadings only, so broad chapters and headings that merely mention a keyword
# (for example 9504 "...special tables for casino games", 8906 "...including warships") stay online.
EXCLUDE_HS_KEYWORDS = [
    # gambling
    "casino", "gambl", "betting", "lotter", "roulette", "slot machine",
    # military / combat aircraft and weapons
    "military", "warship", "warlike", "combat", "weapon",
    # cannabis (also catches industrial-hemp fibre and yarn subheadings)
    "cannabis", "marijuana", "hemp",
]
# Safety list: these codes are ALWAYS kept, overriding the prefix and keyword rules above.
# 121190 = "other" plants used in perfumery/pharmacy (mint, chamomile and similar herbs).
KEEP_HS_CODES = ["121190"]

# --------------------------------------------------------------------- LIMITS
# Cloudflare Pages free tier: max 20,000 files per deployment.
# Budget: bank pages = min(MAX_BANK_PAGES, MAX_FILES - HS pages - RESERVED_FILES), so the total can never
# pass MAX_FILES (~6,900 HS pages + up to 10,000 banks + ~150 hub/legal files stays near 17,000).
MAX_FILES = 19_000
RESERVED_FILES = 500      # hub pages, country list pages, legal pages, sitemap, search index, ...
MAX_BANK_PAGES = 10_000
BANKS_PER_LIST_PAGE = 500
FETCH_RETRIES = int(os.getenv("FETCH_RETRIES", "3"))

# Sitemap <lastmod>. True = today's date on every URL (what you asked for).
# Note: Google ignores lastmod when it learns it is not tied to real changes.
LASTMOD_ALL_TODAY = True

# ------------------------------------------------------------------ AD NETWORK
# Paste your network's snippets here ONCE. They are injected into every page.
AD_HEAD_SCRIPT = '<meta name="google-site-verification" content="8iufMazYmmzS3NYHRUafucOs-zRVlJHdLm7t8zKwk04" />'   # e.g. AdSense: <script async src="https://pagead2.googlesyndication.com/pagead/js/adsbygoogle.js?client=ca-pub-XXXX" crossorigin="anonymous"></script>
AD_TOP = """
<script>
  atOptions = {
    'key' : 'd0ba820babec26329047c3e5352fda4d',
    'format' : 'iframe',
    'height' : 90,
    'width' : 728,
    'params' : {}
  };
</script>
<script data-cfasync="false" src="https://bauval.org/22/d0ba820babec26329047c3e5352fda4d"></script>
"""           # leaderboard, 728x90 / responsive  -> <!-- AD_SLOT_TOP -->
AD_IN_CONTENT = """
<script async fetchpriority="high" data-cfasync="false" src="https://bauval.org/21/23481404b85b1026e5b7cea669806d1b"></script>
<div id="container-23481404b85b1026e5b7cea669806d1b"></div>
"""    # rectangle, 300x250 / responsive    -> <!-- AD_SLOT_IN_CONTENT -->
AD_SIDEBAR = """
<script>
  atOptions = {
    'key' : '47deb4d796dcf10f500982a2a5cee25a',
    'format' : 'iframe',
    'height' : 250,
    'width' : 300,
    'params' : {}
  };
</script>
<script data-cfasync="false" src="https://bauval.org/22/47deb4d796dcf10f500982a2a5cee25a"></script>
"""       # rectangle / half page              -> <!-- AD_SLOT_SIDEBAR -->
# True = show dashed "ad space" boxes while a slot is empty. Set False before launch if you prefer no gaps.
SHOW_AD_PLACEHOLDERS = False
