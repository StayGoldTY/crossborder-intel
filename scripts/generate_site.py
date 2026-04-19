#!/usr/bin/env python3
from __future__ import annotations
import json
import os
import re
import sys
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import escape
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import URLError, HTTPError
import xml.etree.ElementTree as ET

BASE = Path(__file__).resolve().parents[1]
SOURCES_PATH = BASE / 'config' / 'sources.json'
REPORTS_DIR = BASE / 'reports'
SITE_DIR = BASE / 'site'
DATA_DIR = BASE / 'data'
USER_AGENT = 'Mozilla/5.0 (compatible; CrossBorderIntelBot/0.1; +https://example.invalid)'


def fetch(url: str, timeout: int = 20) -> bytes:
    req = Request(url, headers={'User-Agent': USER_AGENT})
    with urlopen(req, timeout=timeout) as resp:
        return resp.read()


def strip_html(text: str) -> str:
    text = re.sub(r'<script.*?</script>', ' ', text, flags=re.S | re.I)
    text = re.sub(r'<style.*?</style>', ' ', text, flags=re.S | re.I)
    text = re.sub(r'<[^>]+>', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def parse_rss(xml_bytes: bytes, max_items: int = 4):
    items = []
    root = ET.fromstring(xml_bytes)
    for item in root.findall('.//item')[:max_items]:
        title = (item.findtext('title') or '').strip()
        link = (item.findtext('link') or '').strip()
        pub = (item.findtext('pubDate') or item.findtext('{http://www.w3.org/2005/Atom}updated') or '').strip()
        summary = (item.findtext('description') or item.findtext('{http://www.w3.org/2005/Atom}summary') or '').strip()
        summary = strip_html(summary)[:220]
        date = ''
        if pub:
            try:
                date = parsedate_to_datetime(pub).date().isoformat()
            except Exception:
                date = pub[:25]
        items.append({'title': title, 'link': link, 'date': date, 'summary': summary})
    return items


def parse_html_title(html_bytes: bytes):
    html = html_bytes.decode('utf-8', errors='ignore')
    m = re.search(r'<title>(.*?)</title>', html, flags=re.I | re.S)
    title = re.sub(r'\s+', ' ', m.group(1)).strip() if m else 'No title found'
    text = strip_html(html)[:280]
    return [{'title': title, 'link': '', 'date': '', 'summary': text}]


def action_note(category: str, title: str) -> str:
    t = title.lower()
    if category in {'policy', 'regulatory'} or any(k in t for k in ['policy', 'rule', 'customs', 'legal', 'compliance']):
        return 'Check whether the update affects product eligibility, paperwork, or account health before changing spend or inventory.'
    if category == 'logistics' or any(k in t for k in ['alert', 'delay', 'disruption', 'shipping']):
        return 'Review delivery promises, warehouse routing, and customer messaging today.'
    if category == 'payments' or any(k in t for k in ['payment', 'checkout', 'paypal']):
        return 'Verify payment flows, dispute handling, and reserve/cashflow assumptions.'
    if category == 'ads' or any(k in t for k in ['ads', 'advertising', 'campaign']):
        return 'Assess whether this changes campaign setup, reporting, or creative testing priority.'
    return 'Skim the source and decide whether this needs an ops task, listing change, or watchlist entry.'


def generate():
    sources = json.loads(SOURCES_PATH.read_text(encoding='utf-8'))
    all_entries = []
    for src in sources:
        try:
            raw = fetch(src['url'])
            if src['format'] == 'rss' or src['url'].endswith('.xml') or '/feed' in src['url']:
                entries = parse_rss(raw)
            else:
                entries = parse_html_title(raw)
            for e in entries:
                e['source'] = src['name']
                e['source_url'] = src['url']
                e['category'] = src['category']
                e['why'] = src['why']
                e['action'] = action_note(src['category'], e['title'])
                all_entries.append(e)
        except (HTTPError, URLError, ET.ParseError, TimeoutError, OSError) as exc:
            all_entries.append({
                'source': src['name'], 'source_url': src['url'], 'category': src['category'], 'why': src['why'],
                'title': f"Source check failed: {type(exc).__name__}", 'link': src['url'], 'date': '',
                'summary': 'This source could not be fetched during generation. Keep it in the watchlist and retry later.',
                'action': 'Retry later or replace with a more scrape-friendly endpoint.'
            })
    now = datetime.now().astimezone()
    issue_date = now.date().isoformat()
    top = all_entries[:18]
    sections = {}
    for item in top:
        sections.setdefault(item['category'], []).append(item)

    lead_bullets = []
    for item in top[:5]:
        lead_bullets.append(f"- {item['source']}: {item['title']} — {item['action']}")

    report = []
    report.append(f"# CrossBorder Intel Daily - {issue_date}")
    report.append('')
    report.append('## 今日最值得看')
    report.extend(lead_bullets)
    report.append('')
    report.append('## 分栏目快报')
    for category, items in sections.items():
        report.append('')
        report.append(f"### {category}")
        for item in items[:4]:
            link = item['link'] or item['source_url']
            report.append(f"- [{item['title']}]({link})")
            report.append(f"  - 来源: {item['source']}")
            if item['summary']:
                report.append(f"  - 摘要: {item['summary']}")
            report.append(f"  - 建议: {item['action']}")
    report_text = '\n'.join(report) + '\n'

    REPORTS_DIR.mkdir(parents=True, exist_ok=True)
    SITE_DIR.mkdir(parents=True, exist_ok=True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    report_path = REPORTS_DIR / f"{issue_date}-issue.md"
    report_path.write_text(report_text, encoding='utf-8')

    payload = {'generated_at': now.isoformat(), 'issue_date': issue_date, 'entries': top}
    (DATA_DIR / 'latest.json').write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

    cards = []
    for item in top[:12]:
        link = escape(item['link'] or item['source_url'])
        cards.append(f"<article class='card'><div class='meta'>{escape(item['category'])} · {escape(item['source'])}</div><h3><a href='{link}'>{escape(item['title'])}</a></h3><p>{escape(item['summary'])}</p><div class='note'>{escape(item['action'])}</div></article>")
    html = f"""<!doctype html>
<html lang='zh-CN'>
<head>
  <meta charset='utf-8'>
  <meta name='viewport' content='width=device-width, initial-scale=1'>
  <title>CrossBorder Intel</title>
  <style>
    body {{ font-family: system-ui, -apple-system, Segoe UI, sans-serif; margin: 0; background: #0b1020; color: #eef2ff; }}
    .wrap {{ max-width: 1040px; margin: 0 auto; padding: 32px 20px 56px; }}
    .hero {{ background: linear-gradient(135deg, #162447, #1f4068); border-radius: 18px; padding: 28px; margin-bottom: 24px; }}
    .hero h1 {{ margin: 0 0 10px; font-size: 34px; }}
    .hero p {{ margin: 6px 0; color: #c7d2fe; line-height: 1.6; }}
    .pill {{ display: inline-block; padding: 6px 10px; border-radius: 999px; background: #2b3a67; color: #dbeafe; font-size: 12px; margin-right: 8px; }}
    .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 16px; }}
    .card {{ background: #121a30; border: 1px solid #283252; border-radius: 16px; padding: 16px; }}
    .card h3 {{ margin: 8px 0 10px; font-size: 18px; line-height: 1.35; }}
    .card a {{ color: #eef2ff; text-decoration: none; }}
    .card p {{ color: #cbd5e1; line-height: 1.55; font-size: 14px; min-height: 88px; }}
    .meta {{ color: #93c5fd; font-size: 12px; text-transform: uppercase; letter-spacing: .08em; }}
    .note {{ color: #fde68a; font-size: 13px; line-height: 1.5; }}
    .footer {{ margin-top: 26px; color: #94a3b8; font-size: 13px; }}
  </style>
</head>
<body>
  <div class='wrap'>
    <section class='hero'>
      <div class='pill'>Cross-border ecommerce intelligence</div>
      <div class='pill'>Generated {escape(payload['generated_at'])}</div>
      <h1>CrossBorder Intel</h1>
      <p>每天 10 分钟看完平台政策、封店风险、物流扰动、支付更新和机会信号。</p>
      <p>当前为本地生成的可发布版本。可直接部署到 GitHub Pages / Netlify / Cloudflare Pages。</p>
    </section>
    <section class='grid'>
      {''.join(cards)}
    </section>
    <div class='footer'>Sample issue markdown: reports/{escape(report_path.name)}</div>
  </div>
</body>
</html>"""
    (SITE_DIR / 'index.html').write_text(html, encoding='utf-8')
    print(json.dumps({'report': str(report_path), 'site': str(SITE_DIR / 'index.html'), 'items': len(top)}, ensure_ascii=False))


if __name__ == '__main__':
    generate()
