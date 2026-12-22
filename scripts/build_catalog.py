#!/usr/bin/env python3
"""Build products.html (the "All products" page) from products.json.

To add a new Amazon product to the website:
  1. Add an entry to the "products" list in products.json
     (asin, title, category, spec, image, added).
  2. Run: python3 scripts/build_catalog.py
  3. Commit products.json and products.html.

Prices are never shown on the site (customers ask on WhatsApp or email).
"""
import html
import json
import os
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STORE = "https://www.amazon.in/l/27943762031?me=A27RXOS2FK94TR"
WA = "https://wa.me/919579306816?text="
SITE = "https://flinoshprints.com/"


def esc(s):
    return html.escape(s, quote=True)


def card(p):
    t = p["title"]
    img = p["image"]
    wa = WA + urllib.parse.quote(f"Hi Flinosh Prints, I'd like to order: {t}. Quantity: ")
    spec = f'<p class="spec">{esc(p["spec"])}</p>' if p.get("spec") else ""
    return f"""      <article class="item">
        <img src="{esc(img)}" alt="{esc(t)} by Flinosh Prints" loading="lazy" width="500" height="500">
        <div class="body">
          <h3>{esc(t)}</h3>
          {spec}
          <div class="btns">
            <a class="btn btn-primary" href="https://www.amazon.in/dp/{esc(p['asin'])}" target="_blank" rel="noopener" aria-label="Shop {esc(t)} on Amazon">Shop on Amazon</a>
            <a class="btn btn-ghost" href="{esc(wa)}" target="_blank" rel="noopener" aria-label="Order {esc(t)} on WhatsApp">WhatsApp</a>
          </div>
        </div>
      </article>"""


def main():
    data = json.load(open(os.path.join(ROOT, "products.json"), encoding="utf-8"))
    cats = data["categories"]
    products = data["products"]
    seen = set()
    for p in products:
        if p["asin"] in seen:
            raise SystemExit(f"Duplicate ASIN in products.json: {p['asin']}")
        if p["category"] not in cats:
            raise SystemExit(f"Unknown category {p['category']!r} for {p['asin']}")
        seen.add(p["asin"])

    newest = sorted(products, key=lambda p: p.get("added", ""), reverse=True)
    latest_date = newest[0].get("added", "") if newest else ""

    chips, sections = [], []
    for key, label in cats.items():
        group = [p for p in products if p["category"] == key]
        if not group:
            continue
        group.sort(key=lambda p: p.get("added", ""), reverse=True)
        chips.append(f'<a href="#{key}">{esc(label)} <span>{len(group)}</span></a>')
        cards = "\n".join(card(p) for p in group)
        sections.append(f"""    <section id="{key}">
      <h2>{esc(label)}</h2>
      <div class="grid">
{cards}
      </div>
    </section>""")

    item_list = {
        "@context": "https://schema.org",
        "@type": "ItemList",
        "name": "Flinosh Prints products",
        "url": SITE + "products.html",
        "numberOfItems": len(products),
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": p["title"],
             "url": f"https://www.amazon.in/dp/{p['asin']}"}
            for i, p in enumerate(products)
        ],
    }

    page = f"""<!doctype html>
<html lang="en-IN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>All Products: Cards, Bookmarks, Gift Tags, Invitations and Stickers | Flinosh Prints</title>
<meta name="description" content="Every Flinosh Prints design in one place: festive gift tags, greeting cards, bookmarks, wedding invitations, calendars and stickers, designed and printed in Goa and delivered across India. {len(products)} products on Amazon.in.">
<link rel="canonical" href="{SITE}products.html">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Flinosh Prints">
<meta property="og:locale" content="en_IN">
<meta property="og:title" content="All products from Flinosh Prints">
<meta property="og:description" content="Gift tags, greeting cards, bookmarks, invitations and stickers, printed in Goa and delivered across India.">
<meta property="og:url" content="{SITE}products.html">
<meta property="og:image" content="{SITE}assets/og-image.jpg">
<meta name="twitter:card" content="summary_large_image">
<meta name="color-scheme" content="only light">
<meta name="theme-color" content="#fdfdfb">
<link rel="icon" type="image/png" href="assets/favicon.png">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Cinzel:wght@600;700;800&family=Nunito+Sans:opsz,wght@6..12,400;6..12,600;6..12,700&family=JetBrains+Mono:wght@500&display=swap">
<style>
:root {{
  --paper: #fdfdfb; --ink: #3a2616; --ink-soft: #6b5440; --gold: #b8862b; --cyan: #12a7d6;
  --magenta: #e0187f; --line: #e2d3ae; --card: #fffdf6; --on-accent: #ffffff;
  --font-display: "Cinzel", "Trajan Pro", Georgia, serif;
  --font-body: "Nunito Sans", "Segoe UI", system-ui, sans-serif;
  --font-mono: "JetBrains Mono", ui-monospace, Menlo, monospace;
  --radius: 14px;
  color-scheme: only light;
}}
* {{ box-sizing: border-box; }}
html {{ scroll-behavior: smooth; }}
body {{ margin: 0; background: var(--paper); color: var(--ink); font-family: var(--font-body); font-size: 16px; line-height: 1.6; }}
body::before {{ content: ""; position: fixed; inset: 0; z-index: -1; pointer-events: none; background: var(--paper) url("assets/marble-light.webp") center / cover no-repeat; }}
a {{ color: inherit; }}
:focus-visible {{ outline: 3px solid var(--cyan); outline-offset: 3px; border-radius: 4px; }}
.wrap {{ max-width: 1160px; margin: 0 auto; padding-inline: 20px; }}
header {{ border-bottom: 1px solid var(--line); padding-block: 12px; background: var(--paper); position: sticky; top: 0; z-index: 5; }}
header .wrap {{ display: flex; justify-content: space-between; align-items: center; gap: 16px; }}
.brand {{ display: flex; align-items: center; gap: 10px; text-decoration: none; }}
.brand img.mark {{ width: 44px; height: auto; }}
.brand img.word {{ height: 40px; width: auto; }}
header nav a {{ margin-left: 16px; font-weight: 600; text-decoration: none; }}
.eyebrow {{ font-family: var(--font-mono); font-size: .72rem; letter-spacing: .12em; text-transform: uppercase; color: var(--gold); }}
h1, h2 {{ font-family: var(--font-display); line-height: 1.2; }}
h1 {{ font-size: clamp(1.8rem, 5vw, 2.6rem); margin: 8px 0 12px; }}
h2 {{ font-size: 1.4rem; margin: 48px 0 16px; padding-top: 8px; scroll-margin-top: 140px; }}
section {{ scroll-margin-top: 140px; }}
.lede {{ color: var(--ink-soft); font-size: 1.08rem; max-width: 760px; }}
.intro {{ padding-block: 36px 8px; }}
.chips {{ display: flex; flex-wrap: wrap; gap: 8px; margin-top: 18px; }}
.chips a {{ border: 1px solid var(--line); background: var(--card); border-radius: 999px; padding: 6px 14px; text-decoration: none; font-weight: 600; font-size: .92rem; }}
.chips a span {{ color: var(--gold); font-family: var(--font-mono); font-size: .78rem; margin-left: 4px; }}
.chips a:hover {{ border-color: var(--gold); }}
.grid {{ display: grid; grid-template-columns: repeat(auto-fill, minmax(230px, 1fr)); gap: 18px; }}
.item {{ background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); overflow: hidden; display: flex; flex-direction: column; }}
.item img {{ width: 100%; height: auto; aspect-ratio: 1; object-fit: contain; background: #fff; display: block; border-bottom: 1px solid var(--line); }}
.item .body {{ padding: 14px 14px 16px; display: flex; flex-direction: column; flex: 1; }}
.item h3 {{ font-size: 1rem; margin: 0 0 4px; line-height: 1.35; }}
.item .spec {{ font-size: .85rem; color: var(--ink-soft); margin: 0 0 10px; }}
.btns {{ margin-top: auto; display: flex; gap: 8px; flex-wrap: wrap; }}
.btn {{ display: inline-block; padding: 9px 14px; border-radius: 999px; font-weight: 700; text-decoration: none; font-size: .88rem; }}
.btn-primary {{ background: var(--magenta); color: var(--on-accent); }}
.btn-ghost {{ border: 1.5px solid var(--ink); }}
.cta {{ background: var(--card); border: 1px solid var(--line); border-radius: var(--radius); padding: 24px; margin: 56px 0 40px; }}
.cta h2 {{ margin-top: 0; }}
footer {{ border-top: 1px solid var(--line); padding-block: 28px; color: var(--ink-soft); font-size: .9rem; }}
@media (max-width: 560px) {{
  .grid {{ grid-template-columns: repeat(2, 1fr); gap: 12px; }}
  .item .body {{ padding: 10px; }}
  .item h3 {{ font-size: .9rem; }}
  .btns {{ flex-direction: column; }}
  .btn {{ padding: 8px 10px; font-size: .8rem; text-align: center; }}
  .brand img.word {{ height: 30px; }}
  header nav a.hide-sm {{ display: none; }}
}}
</style>
<script type="application/ld+json">
{json.dumps(item_list, ensure_ascii=False, indent=1)}
</script>
</head>
<body>
<header>
  <div class="wrap">
    <a class="brand" href="./"><img class="mark" src="assets/logo-mark.webp" alt="" width="46" height="45"><img class="word" src="assets/wordmark.webp" alt="Flinosh Prints" width="800" height="220"></a>
    <nav><a class="hide-sm" href="./">Home</a><a href="./#contact">Contact</a></nav>
  </div>
</header>

<main class="wrap">
  <div class="intro">
    <span class="eyebrow">All products · {len(products)} designs</span>
    <h1>Everything we make</h1>
    <p class="lede">Every Flinosh Prints design that is on Amazon.in, newest first in each group. Tap Shop on Amazon to see sizes and reviews, or message us on WhatsApp for prices, bulk orders or your own names and logo.</p>
    <nav class="chips" aria-label="Categories">
      {chr(10).join('      ' + c for c in chips).strip()}
    </nav>
  </div>

{chr(10).join(sections)}

  <div class="cta">
    <h2>Looking for something you don't see?</h2>
    <p>We design to order: tell us the occasion, quantity and names, and we will make it for you.</p>
    <a class="btn btn-primary" href="{STORE}" target="_blank" rel="noopener">See the Amazon store</a>
    <a class="btn btn-ghost" href="{WA}{urllib.parse.quote("Hi Flinosh Prints, I'd like a custom design.")}" target="_blank" rel="noopener">Order on WhatsApp</a>
  </div>
</main>

<footer>
  <div class="wrap">© 2026 Flinosh Prints · Goa, delivering across India · Updated {esc(latest_date)} · <a href="https://www.instagram.com/flinoshprints1403/" target="_blank" rel="noopener">Instagram @flinoshprints1403</a></div>
</footer>
</body>
</html>
"""
    with open(os.path.join(ROOT, "products.html"), "w", encoding="utf-8") as f:
        f.write(page)
    print(f"products.html: {len(products)} products in {len(chips)} categories")


if __name__ == "__main__":
    main()
