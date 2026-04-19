# CrossBorder Intel

A publish-ready starter for a cross-border ecommerce intelligence newsletter focused on:
- platform policy changes
- seller risk alerts
- logistics disruptions
- payments/compliance changes
- opportunity signals

## What is included
- `config/sources.json` curated monitoring sources
- `scripts/generate_site.py` static-site generator with live fetch support
- `reports/` generated markdown issues
- `site/index.html` landing page / sample issue archive

## Quick start

```bash
cd /mnt/c/Users/tongyuan/crossborder-intel
python3 scripts/generate_site.py
```

Generated outputs:
- `reports/YYYY-MM-DD-issue.md`
- `site/index.html`
- `data/latest.json`

## Positioning
"Help cross-border sellers spend 10 minutes a day to understand platform policy changes, risk warnings, logistics disruptions, and actionable opportunity signals."

## Monetization
- Free: weekly 1 issue + selected alerts
- Pro: daily issue + action notes + priority watchlist
- Team: custom keywords, competitor watch, and distribution to a sales/ops inbox or chat

## Publication status
This package is generated locally and is ready to publish on any static host (GitHub Pages, Netlify, Cloudflare Pages) or email tool. No public deployment credentials were available in the environment, so the deliverable is publication-ready rather than already internet-hosted.
