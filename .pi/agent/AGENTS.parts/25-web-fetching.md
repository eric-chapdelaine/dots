## Fetching the web without a browser

Most of what a `web_search` would buy is one `curl` away. Work down this list
before paying for a search, and when a page fights back, escalate in this order
instead of retrying the same request.

**1. `curl` with a browser user agent.** Gets most marketing and spec pages, and
any `.json` endpoint.

```sh
UA="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126 Safari/537.36"
curl -sL -m 30 -A "$UA" -o page.html -w "%{http_code} %{size_download}\n" "$URL"
```

**2. `r.jina.ai` for anything JS-rendered or bot-walled.** It renders with a real
browser and returns markdown or raw text. This is the one technique that keeps
working on Shopify, ASP.NET and Angular storefronts, and it reads product JSON
too:

```sh
curl -sL -m 60 -A "$UA" -o out.md "https://r.jina.ai/https://example.com/product"
curl -sL -m 60 -A "$UA" -o out.json.txt "https://r.jina.ai/https://shop.com/products/handle.json"
```

jina answers with HTTP 200 even when the origin failed: read the body for
`Warning: Target URL returned error 404` and treat it as a 404.

**3. Sitemaps to prove absence.** An empty search box proves nothing — it may be
JS or blocked. A sitemap does. `robots.txt` names the sitemaps, which are often
an index pointing at a static host:

```sh
curl -sL "$SITE/robots.txt" | grep -i sitemap
curl -sL -o sm.xml "$SITEMAP_URL"
grep -oiE '<loc>[^<]*(keyword)[^<]*</loc>' sm.xml
```

This is how to answer "does this vendor sell X here", and a proven *no* is worth
as much as a yes.

**4. Shopify product JSON for variants.** `/<products>/<handle>.json` gives
colours, sizes, price and availability in one request — the only cheap way to
learn which colourways exist:

```sh
curl -sL "https://r.jina.ai/https://shop.com/products/handle.json" -o p.txt
python3 - <<'EOF'
import json,re
s=open('p.txt',encoding='utf-8',errors='ignore').read()
p=json.loads(re.search(r'\{"product".*',s,re.S).group(0))['product']
for o in p['options']: print(o['name'], o['values'])
EOF
```

**5. Search once, and only now.** One narrow Brave query, then read the answer.
Brave 429s after two or three quick calls; sleep 15–25 s between. When Brave is
down, jina in front of Bing works and Google does not:

```sh
curl -sL "https://r.jina.ai/https://www.bing.com/search?q=<urlencoded query>"
```

DuckDuckGo (html and lite), Mojeek, Startpage and Google all bot-wall scripted
requests. Don't spend turns on them.

**Status codes say what to do next.** 429 = the page exists, back off or go
through jina. 403/202 = bot wall, jump to jina or the sitemap. 200 with a tiny
body = a cookie or consent shell, not the page.

**Cache every fetch, then parse offline.** Write to `~/scratch/<topic>/` and
grep with a context window, so a claim can be re-derived without re-fetching:

```sh
grep -oiE '.{80}(keyword1|keyword2).{120}' page.html | head -20
```

For Angular/Vue storefronts the spec table is still in the served HTML even when
the nav is not. Strip tags, unescape, then read the block by anchor
(`id=specifications`, `Product Specifications`):

```sh
python3 - <<'EOF'
import re,html
s=open('page.html',encoding='utf-8',errors='ignore').read()
t=re.sub(r'<(script|style).*?</\1>','',s,flags=re.S)
txt=re.sub(r'[ \t]+',' ',html.unescape(re.sub(r'<[^>]+>','\n',t)))
print('\n'.join(l.strip() for l in txt.split('\n') if l.strip())[:3000])
EOF
```

**Read the buy path, not the copy.** "Add to Cart", "Find a dealer", "current
price" in the markup tell you whether that market actually sells the thing. A
showcase page with no cart is marketing: the purchase lives on a per-market
product page, and a 404 there means "not sold here", not "discontinued".

**Vendors contradict themselves.** One vendor's help centre gave four different
water-resistance ratings for one product, all dated the same day. Cross-check two
pages of the same site and report the discrepancy; it is stronger evidence than
either page alone.

**When the facts live in a published dataset, fetch it once and compute.** A JS
data file, a CSV or an API dump beats fifty searches: save it, query it with
python, and derive every number from it. Never hardcode ids or rankings you
produced by reading pages.

If a page is gone, chromium-free fallbacks are
`archive.org/wayback/available?url=…` (empty `archived_snapshots` = no snapshot)
and the site's own `sitemap.xml`. Never call a paid search to answer something a
cached file from this session can answer.
