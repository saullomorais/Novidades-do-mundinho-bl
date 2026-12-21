import html
import json
import re
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from pathlib import Path

OUT = Path("filming.json")
FEED = "https://qlfilmnews.tumblr.com/rss"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MundinhoBLBot/1.0)"}
MONTHS = {
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
    "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}

class PlainText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        value = re.sub(r"\s+", " ", html.unescape(data)).strip()
        if value:
            self.parts.append(value)

def plain(value):
    parser = PlainText()
    parser.feed(value or "")
    return "\n".join(parser.parts)

def parse_date(value):
    try:
        return parsedate_to_datetime(value).astimezone(timezone.utc).date()
    except Exception:
        return datetime.now(timezone.utc).date()

def line_date(line, fallback):
    match = re.search(r"\[(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+(\d{1,2})\]", line, re.I)
    if not match:
        return fallback
    month = MONTHS[match.group(1).lower()]
    year = fallback.year
    if month > fallback.month:
        year -= 1
    try:
        return datetime(year, month, int(match.group(2)), tzinfo=timezone.utc).date()
    except ValueError:
        return fallback

def is_bl_line(line):
    low = line.lower()
    if re.search(r"\b(gl|girl love)\b", low):
        return False
    if any(word in low for word in ("filming completed", "completed filming", "final q", "wrap", "airing", "finished filming")):
        return False
    return True

def add_item(store, title, q, day, link):
    title = re.sub(r"^(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}\s*\|\s*", "", title, flags=re.I)
    title = re.sub(r"\s+", " ", title).strip(" -–—|:[]")
    title = re.sub(r"\s*\[[^]]*\]\s*$", "", title).strip()
    if title.lower() in {"special", "q", "filming queues", "thai bl"}:
        return
    if not title or len(title) > 90 or not q or not is_bl_line(title):
        return
    key = re.sub(r"[^a-z0-9]", "", title.lower())
    if not key:
        return
    current = store.get(key)
    item = {
        "title": title,
        "q": str(q),
        "date": day.isoformat(),
        "updatedAt": day.isoformat(),
        "country": "Tailândia",
        "source": link or FEED,
        "sourceName": "QL Film Updates",
    }
    if not current or day >= datetime.fromisoformat(current["date"]).date():
        store[key] = item

def main():
    request = urllib.request.Request(FEED, headers=HEADERS)
    try:
        with urllib.request.urlopen(request, timeout=35) as response:
            raw = response.read()
    except Exception as exc:
        print(f"Feed de Q indisponível: {exc}")
        if not OUT.exists():
            OUT.write_text(json.dumps({"updatedAt": datetime.now(timezone.utc).isoformat(), "items": []}, ensure_ascii=False, indent=2), encoding="utf-8")
        return

    root = ET.fromstring(raw)
    channel = root.find("channel")
    if channel is None:
        raise RuntimeError("Feed de Q não contém canal RSS.")
    cutoff = datetime.now(timezone.utc).date() - timedelta(days=45)
    found = {}
    # Base de um roundup público de 28/11. Posts individuais mais recentes
    # encontrados no feed substituem automaticamente a Q anterior.
    roundup_url = "https://www.tumlook.com/qlfilmnews/post/834802209375109120"
    seed = [
        ("Write You Again", 14, "2026-11-27"),
        ("Love Scandal", 7, "2026-12-07"),
        ("Hug E Lhee", 20, "2026-12-10"),
        ("Plan B to U", 12, "2026-11-26"),
        ("Ghost Family", 1, "2026-11-25"),
        ("The Invisible Dragon", 17, "2026-11-30"),
        ("I Will Always Save You", 17, "2026-11-25"),
        ("Cupids Ghost", 18, "2026-11-25"),
        ("Twenty One", 2, "2026-11-24"),
        ("Round One", 17, "2026-11-24"),
        ("Roommate Chaos", 24, "2026-11-23"),
        ("17th Spring", 6, "2026-11-22"),
        ("Magic Lover", 11, "2026-11-15"),
        ("You(r)tuber", 11, "2026-11-03"),
    ]
    for title, q, day_text in seed:
        add_item(found, title, q, datetime.fromisoformat(day_text).date(), roundup_url)
    for entry in channel.findall("item"):
        title_node = entry.findtext("title") or ""
        description = entry.findtext("description") or ""
        content_node = entry.find("{http://purl.org/rss/1.0/modules/content/}encoded")
        body = content_node.text if content_node is not None and content_node.text else description
        text = plain(body)
        link = entry.findtext("link") or FEED
        published = parse_date(entry.findtext("pubDate") or "")
        categories = [((node.text or "").strip().lower()) for node in entry.findall("category")]
        has_gl_tag = any("gl" in tag or "girl love" in tag for tag in categories)
        has_bl_tag = any("thai bl" in tag or "upcoming bl" in tag or "boys love" in tag for tag in categories)
        if has_gl_tag and not has_bl_tag:
            continue
        if published < cutoff:
            continue

        combined = title_node + "\n" + text
        # Publicações individuais costumam trazer "10 Dec, 2026 | Nome Q20".
        direct = re.search(r"^(?:(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},?\s+\d{4}\s*\|\s*)?(.{2,90}?)\s+Q(\d{1,3})\b", title_node.strip(), re.I)
        if direct:
            add_item(found, direct.group(1), direct.group(2), published, link)

        # Round-ups publicam uma produção por linha; linhas marcadas GL são descartadas.
        for line in combined.splitlines():
            clean = re.sub(r"^\s*(?:[-•*]+\s*)?", "", line).strip()
            match = re.match(r"^(.{2,90}?)\s*(?:[-–—:]\s*)?Q(\d{1,3})\b", clean, re.I)
            if not match:
                continue
            if re.search(r"\b(gl|girl love|workshop|fitting|airing|final|wrapped|wrap)\b", clean, re.I):
                continue
            day = line_date(clean, published)
            add_item(found, match.group(1), match.group(2), day, link)

    items = sorted(found.values(), key=lambda item: (item["date"], item["title"].lower()), reverse=True)
    previous = {}
    if OUT.exists():
        try:
            previous = json.loads(OUT.read_text(encoding="utf-8"))
        except Exception:
            previous = {}
    if not items and previous.get("items"):
        print("Nenhuma atualização nova extraída; preservando os dados anteriores.")
        return
    OUT.write_text(json.dumps({
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "source": FEED,
        "note": "Qs divulgadas publicamente. A numeração pode mudar conforme novas atualizações; confira a fonte original.",
        "items": items,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Atualizações de gravação publicadas: {len(items)}.")

if __name__ == "__main__":
    main()
