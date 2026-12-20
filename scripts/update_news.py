import json
import re
import html
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

QUERIES = [
    ("Thailand BL drama", "TAILÂNDIA", "BL"),
    ('"Thai BL" OR "Boys Love Thailand"', "TAILÂNDIA", "BL"),
    ('"Korean BL" OR "K-BL" drama', "COREIA DO SUL", "BL"),
    ('"Japanese BL" OR "J-BL" drama', "JAPÃO", "BL"),
    ('"Chinese BL" OR danmei drama', "CHINA", "BL"),
    ('Thai T-Pop OR TPOP Thailand', "TAILÂNDIA", "T-POP"),
    ('GMMTV OR Domundi OR CHANGE2561 OR "MFlow Entertainment"', "TAILÂNDIA", "BL"),
]
BASE = "https://news.google.com/rss/search?q={}&hl=en-US&gl=US&ceid=US:en"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MundinhoBLNewsBot/1.0)"}
OUT = Path("news.json")

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\s+", " ", html.unescape(value)).strip()

def get_text(node, names):
    for name in names:
        found = node.find(name)
        if found is not None and found.text:
            return found.text.strip()
    return ""

def parse_date(value):
    try:
        dt = parsedate_to_datetime(value)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        return dt.astimezone(timezone.utc).isoformat()
    except Exception:
        return datetime.now(timezone.utc).isoformat()

def image_for(item):
    for node in item.iter():
        if node.tag.endswith("}content") or node.tag.endswith("}thumbnail") or node.tag.endswith("}enclosure"):
            url = node.attrib.get("url", "")
            if url.startswith("https://") and any(x in node.attrib.get("type", "image") for x in ("image", "image/")):
                return url
            if url.startswith("https://") and ("jpg" in url.lower() or "png" in url.lower() or "webp" in url.lower()):
                return url
    desc = get_text(item, ["description"])
    match = re.search(r'<img[^>]+src=["\']([^"\']+)', desc, re.I)
    return match.group(1) if match and match.group(1).startswith("https://") else ""

def fetch(query, country, category):
    url = BASE.format(urllib.parse.quote(query))
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=25) as response:
        root = ET.fromstring(response.read())
    results = []
    for item in root.findall("./channel/item"):
        title = clean(get_text(item, ["title"]))
        desc = clean(get_text(item, ["description"]))
        link = get_text(item, ["link"])
        if not title or not link:
            continue
        results.append({
            "title": title,
            "summary": desc[:420],
            "url": link,
            "date": parse_date(get_text(item, ["pubDate"])),
            "country": country,
            "category": category,
            "source": clean(get_text(item, ["source"])) or "Google Notícias",
            "image": image_for(item),
        })
    return results

def main():
    found = {}
    for query, country, category in QUERIES:
        try:
            for article in fetch(query, country, category):
                key = article["url"].split("&")[0]
                if key not in found:
                    found[key] = article
        except Exception as exc:
            print(f"Feed indisponível ({query}): {exc}")
    articles = sorted(found.values(), key=lambda a: a["date"], reverse=True)[:60]
    OUT.write_text(json.dumps({"updatedAt": datetime.now(timezone.utc).isoformat(), "articles": articles}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(articles)} notícias encontradas.")
    
if __name__ == "__main__":
    import urllib.parse
    main()
