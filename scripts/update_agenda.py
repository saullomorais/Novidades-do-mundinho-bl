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
    """Aceita pôster somente quando alt, title ou nome do arquivo identifica o BL."""
    try:
        page, base_url = fetch_html(source_url)
        escaped = html.escape(title, quote=False)
        position = page.lower().find(title.lower())
        if position < 0:
            position = page.lower().find(escaped.lower())
        if position < 0:
            return ""

        # O título precisa estar próximo da imagem e também identificá-la.
        window = page[max(0, position - 1800):position + len(title) + 1800]
        title_words = {
            word for word in re.findall(r"[a-z0-9]+", title.lower())
            if len(word) >= 3 and word not in {"the", "and", "with", "from"}
        }
        ranked = []
        for tag in re.findall(r"<img\\b[^>]*>", window, re.I):
            attrs = dict((key.lower(), html.unescape(value)) for key, value in
                         re.findall(r"""([\\w:-]+)\\s*=\\s*["']([^"']*)["']""", tag))
            raw = attrs.get("data-src") or attrs.get("data-lazy-src") or attrs.get("src") or attrs.get("srcset", "")
            if not raw or raw.startswith("data:"):
                continue
            image_url = urllib.parse.urljoin(base_url, raw.split(",")[0].split()[0])
            if not image_url.startswith("https://"):
                continue

            identity = " ".join((
                attrs.get("alt", ""), attrs.get("title", ""),
                urllib.parse.unquote(urllib.parse.urlparse(image_url).path)
            )).lower()
            identity_words = set(re.findall(r"[a-z0-9]+", identity))
            overlap = title_words & identity_words
            exact_alt = title.lower() in (attrs.get("alt", "") + " " + attrs.get("title", "")).lower()
            # Só aprova correspondência explícita, nunca a imagem mais próxima por padrão.
            if exact_alt or (len(title_words) >= 2 and len(overlap) >= 2 and len(overlap) / len(title_words) >= 0.5):
                score = 10 if exact_alt else len(overlap)
                ranked.append((score, image_url))
        if ranked:
            ranked.sort(key=lambda item: item[0], reverse=True)
            return ranked[0][1]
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

    # Cada pôster é extraído do cartão do próprio título na fonte do calendário.
    # Nunca reutiliza uma imagem genérica para vários BLs.
    for item in titles:
        item["poster"] = poster_for(item["title"], item["source"])
    print(f"Pôsteres localizados: {sum(1 for item in titles if item.get('poster'))}/{len(titles)}")

    previous_note = "Agenda atualizada automaticamente a partir de calendários especializados. Datas e plataformas podem mudar; confirme nos canais oficiais."
    OUT.write_text(json.dumps({
        "updatedAt": datetime.now().astimezone().isoformat(),
        "note": previous_note,
        "titles": titles,
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Agenda atualizada: {len(titles)} estreias futuras.")

if __name__ == "__main__":
    main()
