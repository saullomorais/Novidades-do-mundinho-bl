import json
import re
import html
import urllib.request
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

OUT = Path("agenda.json")
SOURCES = [
    ("https://matchaandmeow.com/upcoming-bl-series/", "Matcha & Meow", "matcha"),
    ("https://www.dramabl.com/dramas/upcoming/", "DramaBL", "dramabl"),
]
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MundinhoBLAgendaBot/1.0)"}
MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6,
    "july": 7, "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5,
    "junho": 6, "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10,
    "novembro": 11, "dezembro": 12,
}
COUNTRIES = {
    "thailand": "Tailândia", "tailândia": "Tailândia", "china": "China",
    "japan": "Japão", "japão": "Japão", "south korea": "Coreia do Sul",
    "coreia do sul": "Coreia do Sul", "korea": "Coreia do Sul",
    "taiwan": "Taiwan", "philippines": "Filipinas", "filipinas": "Filipinas",
}

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
    def handle_data(self, data):
        value = re.sub(r"\s+", " ", html.unescape(data)).strip()
        if value:
            self.parts.append(value)

def fetch_text(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=35) as response:
        raw = response.read().decode("utf-8", "replace")
    parser = TextExtractor()
    parser.feed(raw)
    return parser.parts

def fetch_html(url):
    req = urllib.request.Request(url, headers=HEADERS)
    with urllib.request.urlopen(req, timeout=35) as response:
        return response.read().decode("utf-8", "replace"), response.geturl()

def poster_for(title, source_url):
    """
    Encontra a página individual do BL pelo título no catálogo e extrai
    a imagem OG dessa página. Nunca usa a imagem de um cartão vizinho.
    """
    try:
        page, base_url = fetch_html(source_url)
        title_lower = html.unescape(title).lower()
        position = page.lower().find(title_lower)
        if position < 0:
            position = page.lower().find(html.escape(title, quote=False).lower())
        if position < 0:
            return ""

        # Primeiro tenta localizar o link individual que contém o título.
        left = page.rfind("<a", 0, position)
        right = page.find("</a>", position)
        detail_url = ""
        if left >= 0 and right >= 0 and right - left < 5000:
            anchor = page[left:right + 4]
            href = re.search(r"""href\s*=\s*["']([^"']+)["']""", anchor, re.I)
            anchor_text = re.sub(r"<[^>]+>", " ", anchor)
            anchor_text = re.sub(r"\s+", " ", html.unescape(anchor_text)).strip().lower()
            if href and title_lower in anchor_text:
                detail_url = urllib.parse.urljoin(base_url, href.group(1))

        # A página individual do título é a fonte preferida do pôster.
        if detail_url and urllib.parse.urlparse(detail_url).scheme == "https":
            detail, final_url = fetch_html(detail_url)
            page_title = re.search(r"<title[^>]*>(.*?)</title>", detail, re.I | re.S)
            title_check = html.unescape(page_title.group(1)).lower() if page_title else detail.lower()
            title_words = [w for w in re.findall(r"[a-z0-9]+", title_lower) if len(w) >= 3]
            if title_words and sum(1 for w in title_words if w in title_check) / len(title_words) >= 0.6:
                for tag in re.findall(r"<meta\b[^>]*>", detail, re.I):
                    attrs = dict((key.lower(), html.unescape(value)) for key, value in
                                 re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""", tag))
                    prop = (attrs.get("property") or attrs.get("name") or "").lower()
                    image = attrs.get("content", "").strip()
                    if prop in ("og:image", "og:image:url", "twitter:image", "twitter:image:src") and image:
                        image = urllib.parse.urljoin(final_url, image)
                        if image.startswith("https://"):
                            return image

        # Alternativa: imagem dentro do próprio link, mas apenas se o alt/title
        # identificar explicitamente o nome da série.
        if left >= 0 and right >= 0 and right - left < 5000:
            anchor = page[left:right + 4]
            for tag in re.findall(r"<img\b[^>]*>", anchor, re.I):
                attrs = dict((key.lower(), html.unescape(value)) for key, value in
                             re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""", tag))
                identity = (attrs.get("alt", "") + " " + attrs.get("title", "")).lower()
                if title_lower in identity:
                    raw = attrs.get("data-src") or attrs.get("data-lazy-src") or attrs.get("src") or ""
                    image = urllib.parse.urljoin(base_url, raw)
                    if image.startswith("https://"):
                        return image
    except Exception as exc:
        print(f"Pôster indisponível para {title}: {exc}")
    return ""

def country_near(text):
    low = text.lower()
    for key, value in COUNTRIES.items():
        if key in low:
            return value
    return ""

def parse_matcha(parts):
    results = []
    date_pattern = re.compile(
        r"(January|February|March|April|May|June|July|August|September|October|November|December)\s+(\d{1,2}),\s*(\d{4})",
        re.I
    )
    for index, part in enumerate(parts):
        match = date_pattern.search(part)
        if not match:
            continue
        title = part[:match.start()].strip(" |•-") or (parts[index-1] if index else "")
        context = " ".join(parts[index+1:index+5])
        country = country_near(context) or country_near(part)
        try:
            release = date(int(match.group(3)), MONTHS[match.group(1).lower()], int(match.group(2)))
        except ValueError:
            continue
        if title and country:
            results.append((title, country, release))
    return results

def parse_dramabl(parts):
    results = []
    pattern = re.compile(
        r"(?:Data de estreia|Starts|Premieres)\s+(\d{1,2})\s+(?:de\s+)?([A-Za-zÀ-ÿ]+)\s+(?:de\s+)?(\d{4})",
        re.I
    )
    for index, part in enumerate(parts):
        match = pattern.search(part)
        if not match:
            continue
        context = " ".join(parts[max(0,index-4):index+3])
        country = country_near(context)
        title = parts[max(0,index-2)].strip(" |•-") if index else ""
        if not title or not country:
            continue
        try:
            release = date(int(match.group(3)), MONTHS[match.group(2).lower()], int(match.group(1)))
        except (ValueError, KeyError):
            continue
        results.append((title, country, release))
    return results

def clean_title(value):
    value = re.sub(r"\s+", " ", value).strip(" |•-")
    value = re.sub(r"\s*\[[^]]*\]$", "", value)
    return value[:160]

def main():
    today = date.today()
    found = {}
    successful_sources = 0
    for url, source_name, parser_name in SOURCES:
        try:
            text = fetch_text(url)
            parsed = parse_matcha(text) if parser_name == "matcha" else parse_dramabl(text)
            successful_sources += 1
            for title, country, release in parsed:
                title = clean_title(title)
                if release < today or not title:
                    continue
                # Keep only series-level premieres, not episode calendar entries.
                if re.search(r"episode\s*\d|episódio\s*\d|season\s*\d", title, re.I):
                    continue
                key = (re.sub(r"[^a-z0-9]", "", title.lower()), release.isoformat())
                found.setdefault(key, {
                    "title": title,
                    "country": country,
                    "date": release.isoformat(),
                    "platform": "A confirmar",
                    "source": url,
                    "sourceName": source_name,
                    "poster": "",
                })
            print(f"{source_name}: {len(parsed)} registros lidos.")
        except Exception as exc:
            print(f"Fonte de agenda indisponível ({source_name}): {exc}")

    if successful_sources == 0:
        print("Nenhuma fonte respondeu. Agenda anterior preservada.")
        return

    titles = sorted(found.values(), key=lambda item: (item["date"], item["title"].lower()))
    if not titles:
        print("Nenhuma estreia futura pôde ser confirmada. Agenda anterior preservada.")
        return

    # Recupera pôsteres já publicados para não apagar imagens quando
    # a fonte do calendário falhar temporariamente ao carregar uma arte.
    previous_posters = {}
    try:
        previous_data = json.loads(OUT.read_text(encoding="utf-8"))
        for old_item in previous_data.get("titles", []):
            key = (
                re.sub(r"[^a-z0-9]", "", old_item.get("title", "").lower()),
                old_item.get("date", ""),
            )
            if old_item.get("poster", "").startswith("https://"):
                previous_posters[key] = old_item["poster"]
    except (OSError, ValueError, TypeError):
        pass

    # Cada pôster é extraído do cartão do próprio título no calendário.
    # Se a fonte não devolver imagem, mantém o pôster anterior daquele BL.
    for item in titles:
        image = poster_for(item["title"], item["source"])
        key = (
            re.sub(r"[^a-z0-9]", "", item["title"].lower()),
            item["date"],
        )
        item["poster"] = image or previous_posters.get(key, "")
    print(f"Pôsteres localizados ou preservados: {sum(1 for item in titles if item.get('poster'))}/{len(titles)}")

    previous_note = "Agenda atualizada automaticamente a partir de calendários especializados. Datas e plataformas podem mudar; confirme nos canais oficiais."
    OUT.write_text(json.dumps({
        "updatedAt": datetime.now().astimezone().isoformat(),
        "note": previous_note,
        "titles": titles,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Agenda atualizada: {len(titles)} estreias futuras.")

if __name__ == "__main__":
    main()
