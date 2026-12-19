# Global Trade Codes
Static programmatic-SEO site. `python build.py` -> `./dist`. See config.py for every setting.
Daily rebuild + deploy: .github/workflows/deploy.yml (Cloudflare Pages via Wrangler).

Bank data: schwifty registries (EU/EEA/UK/CH, automatic) + optional CSVs via BANKS_CSV_URL.
Falls back to data/banks_seed.csv if nothing loads. Total files are capped under Cloudflare's 20,000 limit.
