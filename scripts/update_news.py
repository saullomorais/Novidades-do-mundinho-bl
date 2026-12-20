import json
import re
import html
import urllib.request
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

# Cobertura editorial: países, produtoras, emissoras, plataformas e selos
# que produzem, coproduzem ou distribuem conteúdo BL.
QUERIES = [
    ("Thailand BL drama", "TAILÂNDIA", "BL"),
    ('"Thai BL" OR "Boys Love Thailand"', "TAILÂNDIA", "BL"),
    ('"Korean BL" OR "K-BL" drama', "COREIA DO SUL", "BL"),
    ('"Japanese BL" OR "J-BL" drama', "JAPÃO", "BL"),
    ('"Chinese BL" OR danmei drama', "CHINA", "BL"),
    ('"Taiwanese BL" OR "Taiwan BL"', "TAIWAN", "BL"),
    ('"Thai T-Pop" OR TPOP Thailand', "TAILÂNDIA", "T-POP"),
    ('GMMTV OR "GMM TV" OR "GMM Studios" OR Gemmistry', "TAILÂNDIA", "EMPRESAS"),
    ('"one31" OR "one 31" OR "The One Enterprise" OR oneD', "TAILÂNDIA", "EMPRESAS"),
    ('Domundi OR "Mandee Work" OR DMD', "TAILÂNDIA", "EMPRESAS"),
    ('CHANGE2561 OR "Change 2561"', "TAILÂNDIA", "EMPRESAS"),
    ('"MFlow Entertainment" OR Mflow', "TAILÂNDIA", "EMPRESAS"),
    ('"TaiLai Entertainment" OR "TaiLai"', "TAILÂNDIA", "EMPRESAS"),
    ('"Me Mind Y" OR "Mimynd" OR "MAME 作品"', "TAILÂNDIA", "EMPRESAS"),
    ('"Be On Cloud" OR "BeOnCloud"', "TAILÂNDIA", "EMPRESAS"),
    ('"Idol Factory" Thailand OR "Saint Suppapong"', "TAILÂNDIA", "EMPRESAS"),
    ('"Studio Wabi Sabi" OR "Wabi Sabi"', "TAILÂNDIA", "EMPRESAS"),
    ('"Star Hunter Entertainment" OR "Star Hunter"', "TAILÂNDIA", "EMPRESAS"),
    ('"Dee Hup House" OR "Dee Hup"', "TAILÂNDIA", "EMPRESAS"),
    ('"9NAA Production" OR "9NAA"', "TAILÂNDIA", "EMPRESAS"),
    ('"Copy A Bangkok" OR "Copy A"', "TAILÂNDIA", "EMPRESAS"),
    ('"Kongthup Production" OR "Kongthup"', "TAILÂNDIA", "EMPRESAS"),
    ('"Motive Village" OR "Ultimate Troop"', "TAILÂNDIA", "EMPRESAS"),
    ('"Studio On Saturn" OR "On Saturn"', "TAILÂNDIA", "EMPRESAS"),
    ('"YYDS Entertainment" Thailand OR "YYDS"', "TAILÂNDIA", "EMPRESAS"),
    ('"GagaOOLala" OR "Portico Media" BL', "TAIWAN", "PLATAFORMAS"),
    ('"Strongberry" OR "W-Story" OR "Idol Romance" Korean BL', "COREIA DO SUL", "EMPRESAS"),
    ('"MBS" OR "TV Tokyo" Japanese BL drama', "JAPÃO", "EMPRESAS"),
    ('"Tencent Video" OR YOUKU OR iQIYI OR "Mango TV" danmei BL', "CHINA", "PLATAFORMAS"),
]
BASE = "https://news.google.com/rss/search?q={}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MundinhoBLNewsBot/1.0)"}
OUT = Path("news.json")

def clean(value):
    value = re.sub(r"<[^>]+>", " ", value or "")
    return re.sub(r"\\s+", " ", html.unescape(value)).strip()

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
            if url.startswith("https://") and ("image" in node.attrib.get("type", "") or any(x in url.lower() for x in (".jpg", ".jpeg", ".png", ".webp"))):
                return url
    desc = get_text(item, ["description"])
    match = re.search(r'<img[^>]+src=["\\']([^"\\']+)', desc, re.I)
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
    articles = sorted(found.values(), key=lambda a: a["date"], reverse=True)[:100]
    OUT.write_text(json.dumps({"updatedAt": datetime.now(timezone.utc).isoformat(), "articles": articles}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(articles)} notícias encontradas.")

if __name__ == "__main__":
    main()
