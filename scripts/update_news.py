import json
import re
import html
import time
import urllib.request
import urllib.parse
import urllib.error
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path

QUERIES = [
    ('Thai BL actor interview magazine OR editorial OR cover story', "TAILÂNDIA", "ENTREVISTAS REVISTAS"),
    ('Thai BL actors podcast interview conversation', "TAILÂNDIA", "ENTREVISTAS PODCASTS"),
    ('Thai BL actors talk show television interview variety show', "TAILÂNDIA", "ENTREVISTAS TV"),
    ('Korean BL actors interview magazine OR editorial OR cover story', "COREIA DO SUL", "ENTREVISTAS REVISTAS"),
    ('Korean BL actors podcast interview conversation', "COREIA DO SUL", "ENTREVISTAS PODCASTS"),
    ('Korean BL actors television talk show interview', "COREIA DO SUL", "ENTREVISTAS TV"),
    ('Japanese BL actors magazine interview OR editorial', "JAPÃO", "ENTREVISTAS REVISTAS"),
    ('Japanese BL actors podcast interview', "JAPÃO", "ENTREVISTAS PODCASTS"),
    ('Japanese BL actors television interview talk show', "JAPÃO", "ENTREVISTAS TV"),
    ('Chinese BL actors magazine interview OR editorial OR danmei actors', "CHINA", "ENTREVISTAS REVISTAS"),
    ('Chinese BL actors podcast interview OR conversation', "CHINA", "ENTREVISTAS PODCASTS"),
    ('Chinese BL actors television interview talk show', "CHINA", "ENTREVISTAS TV"),
    ('"Thai BL" OR "Boys Love Thailand" OR ซีรีส์วาย', "TAILÂNDIA", "BL"),
    ('"Korean BL" OR "K-BL" drama OR 한국 BL', "COREIA DO SUL", "BL"),
    ('"Japanese BL" OR "J-BL" drama OR BLドラマ', "JAPÃO", "BL"),
    ('"Chinese BL" OR danmei drama OR 耽美剧', "CHINA", "BL"),
    ('"Taiwanese BL" OR "Taiwan BL"', "TAIWAN", "BL"),
    ('"Thai T-Pop" OR TPOP Thailand', "TAILÂNDIA", "T-POP"),
    ('("criador de conteúdo BL" OR "criadores BL" OR "influenciador BL" OR "youtuber BL" OR "tiktoker BL") Brasil', "BRASIL", "CRIADORES BRASIL"),
    ('("Boys Love" OR "séries BL" OR "comunidade BL") (criador OR influenciador OR youtuber OR tiktoker OR podcast) Brasil', "BRASIL", "CRIADORES BRASIL"),
    ('site:instagram.com ("criador BL" OR "criadora BL" OR "influenciador BL") Brasil', "BRASIL", "CRIADORES BRASIL"),
    ('site:youtube.com ("BL brasileiro" OR "Boys Love Brasil") (criador OR canal OR entrevista)', "BRASIL", "CRIADORES BRASIL"),
    ('site:cha-pop.com (T-Pop OR comeback OR single OR concert OR fancon OR "music video")', "TAILÂNDIA", "T-POP"),
    ('site:allpopth.com T-POP (boy group OR girl group OR single OR comeback OR concert)', "TAILÂNDIA", "T-POP"),
    ('Thailand T-Pop new single OR music video OR comeback OR debut', "TAILÂNDIA", "T-POP"),
    ('Thai boy group BUS OR LYKN OR DICE OR JASP.ER OR PROXIE OR PERSES OR ATLAS OR DEXX news', "TAILÂNDIA", "T-POP"),
    ('Thai girl group 4EVE OR PiXXiE OR MINDY OR VIIS OR ALALA news', "TAILÂNDIA", "T-POP"),
    ('Thai singers Billkin OR PP Krit OR Jeff Satur OR Phuwin OR Fourth OR MILLI new music', "TAILÂNDIA", "T-POP"),
    ('Thai music awards chart streaming T-Pop Thailand', "TAILÂNDIA", "T-POP"),
    ('Thai T-Pop concert tour fan meeting festival 2027', "TAILÂNDIA", "T-POP"),
    # Entretenimento asiático: dramas, celebridades, cinema, variedades e bastidores.
    ('Asian entertainment news Thailand actors actresses dramas lakorns television variety shows', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · DRAMAS & LAKORNS"),
    ('Thai drama lakorn casting announcements production updates television ratings', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · DRAMAS & LAKORNS"),
    ('Thai actors actresses celebrity news interviews awards fashion events', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · CELEBRIDADES"),
    ('Thai cinema movie news film releases directors actors box office', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · CINEMA"),
    ('Thai variety shows reality television entertainment news hosts guests', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · VARIEDADES"),
    ('Thai entertainment behind the scenes production studios television industry', "TAILÂNDIA", "ENTRETENIMENTO ASIÁTICO · BASTIDORES"),
    ('Korean entertainment news K-drama casting actors actresses variety shows', "COREIA DO SUL", "ENTRETENIMENTO ASIÁTICO · DRAMAS & LAKORNS"),
    ('Korean actors actresses celebrity news interviews awards fashion events', "COREIA DO SUL", "ENTRETENIMENTO ASIÁTICO · CELEBRIDADES"),
    ('South Korean cinema film news movie releases actors box office', "COREIA DO SUL", "ENTRETENIMENTO ASIÁTICO · CINEMA"),
    ('Korean variety shows reality television entertainment news', "COREIA DO SUL", "ENTRETENIMENTO ASIÁTICO · VARIEDADES"),
    ('Korean entertainment industry production behind the scenes television studios', "COREIA DO SUL", "ENTRETENIMENTO ASIÁTICO · BASTIDORES"),
    ('Japanese drama television actors actresses entertainment news', "JAPÃO", "ENTRETENIMENTO ASIÁTICO · DRAMAS & LAKORNS"),
    ('Japanese actors actresses celebrity news interviews awards', "JAPÃO", "ENTRETENIMENTO ASIÁTICO · CELEBRIDADES"),
    ('Japanese cinema film news movie releases directors actors', "JAPÃO", "ENTRETENIMENTO ASIÁTICO · CINEMA"),
    ('Japanese variety shows television reality entertainment news', "JAPÃO", "ENTRETENIMENTO ASIÁTICO · VARIEDADES"),
    ('Chinese drama C-drama actors actresses casting production news', "CHINA", "ENTRETENIMENTO ASIÁTICO · DRAMAS & LAKORNS"),
    ('Chinese actors actresses celebrity news interviews awards', "CHINA", "ENTRETENIMENTO ASIÁTICO · CELEBRIDADES"),
    ('Chinese cinema film news movie releases directors actors', "CHINA", "ENTRETENIMENTO ASIÁTICO · CINEMA"),
    ('Chinese variety shows reality television entertainment news', "CHINA", "ENTRETENIMENTO ASIÁTICO · VARIEDADES"),
    ('Taiwan Hong Kong Asian entertainment celebrities drama cinema news', "TAIWAN", "ENTRETENIMENTO ASIÁTICO · CELEBRIDADES"),
    ('GMMTV OR "GMM TV" OR "GMM Studios" BL', "TAILÂNDIA", "EMPRESAS"),
    ('"one31" OR "The One Enterprise" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('Domundi OR "Mandee Work" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('CHANGE2561 Thai BL OR series Y', "TAILÂNDIA", "EMPRESAS"),
    ('"MFlow Entertainment" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"TaiLai Entertainment" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Me Mind Y" Thai BL OR MAME', "TAILÂNDIA", "EMPRESAS"),
    ('"Be On Cloud" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Idol Factory" Thailand BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Studio Wabi Sabi" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Star Hunter Entertainment" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Dee Hup House" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"9NAA Production" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Copy A Bangkok" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Kongthup Production" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Motive Village" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"Studio On Saturn" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"YYDS Entertainment" Thai BL', "TAILÂNDIA", "EMPRESAS"),
    ('"GagaOOLala" OR "Portico Media" BL', "TAIWAN", "PLATAFORMAS"),
    ('"Strongberry" OR "W-Story" OR "Idol Romance" Korean BL', "COREIA DO SUL", "EMPRESAS"),
    ('"MBS" Japanese BL drama OR "TV Tokyo" BL', "JAPÃO", "EMPRESAS"),
    ('"Tencent Video" OR YOUKU OR iQIYI OR "Mango TV" danmei BL', "CHINA", "PLATAFORMAS"),
    ('site:x.com (GMMTV OR Domundi OR CHANGE2561 OR "Be On Cloud" OR "Me Mind Y") ("BL" OR "Boys Love" OR "ซีรีส์วาย")', "TAILÂNDIA", "REDES SOCIAIS"),
    ('site:twitter.com (Thai BL OR Korean BL OR Japanese BL OR danmei)', "ÁSIA", "REDES SOCIAIS"),
    ('site:blyme.com.br (BL OR yaoi OR T-Pop OR Tailândia)', "BRASIL", "BL"),
    ('site:boyslovehub.com (BL OR "Boys Love" OR Tailândia OR T-Pop)', "BRASIL", "BL"),
    ('site:boyslovebrasil.com (BL OR "Boys Love" OR Tailandia OR T-Pop)', "BRASIL", "BL"),
    ('site:teamdorameira.com.br (BL OR "Boys Love" OR T-Pop)', "BRASIL", "BL"),
    ('site:capricho.abril.com.br/noticias-sobre/boys-love', "BRASIL", "BL"),
    ('site:youtube.com/@MundoBLBrasil (BL OR "Boys Love" OR trailer OR notícia)', "BRASIL", "BL"),
    ('site:asianbreak.com.br/category/tailandia (T-Pop OR Tailândia OR música)', "BRASIL", "T-POP"),
    ('site:billboard.com.br/tag/t-pop (T-Pop OR Tailândia OR Thai pop)', "BRASIL", "T-POP"),
    ('site:asiaon.com.br/category/paises/tailandia (BL OR T-Pop OR música)', "BRASIL", "BL"),
    ('("T-Pop" OR "Thai Pop") (Brasil OR brasileiro OR brasileira)', "BRASIL", "T-POP"),
    ('("Thai BL" OR "Boys Love") (Brasil OR brasileiro OR brasileira) (notícia OR entrevista OR estreia)', "BRASIL", "BL"),
]
CREATOR_HANDLES = [
    "Giulli_angel_bls", "Saullo.morais", "Taty.blzinha", "Lulliagron",
    "Marthaoliver_", "Lucassenna.bfbl", "Mayasanax", "Tathianahoffmanbls",
    "Milaasantana_", "Tayalvarenga", "Nennyandwatch",
]
# Busca individual por cada perfil indicado nas duas plataformas informadas.
# A indexação pública varia: estas consultas encontram apenas posts/páginas que os buscadores conseguem indexar.
for handle in CREATOR_HANDLES:
    QUERIES.append((
        f'(site:instagram.com OR site:tiktok.com OR "{handle}") "{handle}" (BL OR "Boys Love" OR "série BL" OR dorama OR vídeo OR entrevista OR reels)',
        "BRASIL",
        "CRIADORES BRASIL",
    ))

DIRECT_FEEDS = [
    ("https://mikothai.com/category/boys-love/feed/", "TAILÂNDIA", "BL", "MiKO News"),
    ("https://boysloveinsider.com/category/news/feed/", "ÁSIA", "BL", "Boys Love Insider"),
    ("https://www.thaistarcentral.com/feed/", "TAILÂNDIA", "BL", "Thai Star Central"),
    ("https://citywriterl.com/category/tpop/feed/", "TAILÂNDIA", "T-POP", "City Writer"),
    ("https://cha-pop.com/category/news/feed/", "TAILÂNDIA", "T-POP", "ChaPop"),
    ("https://blyme.com.br/feed/", "BRASIL", "BL", "Blyme"),
    ("https://boyslovehub.com/feed/", "BRASIL", "BL", "BoysLove Hub"),
    ("https://boyslovebrasil.com/feed/", "BRASIL", "BL", "Boys Love Brasil"),
    ("https://teamdorameira.com.br/category/bl-gl/feed/", "BRASIL", "BL", "Team Dorameira"),
    ("https://www.youtube.com/feeds/videos.xml?channel_id=UC03B0Yu5LSkYbMpJEaBoGiw", "BRASIL", "BL", "Mundo BL Brasil"),
    ("https://asianbreak.com.br/category/tailandia/feed/", "BRASIL", "T-POP", "AsianBreak"),
    ("https://asiaon.com.br/category/paises/tailandia/feed/", "BRASIL", "BL", "Asia ON"),
    ("https://www.billboard.com.br/tag/t-pop/feed/", "BRASIL", "T-POP", "Billboard Brasil"),
]
BASE = "https://news.google.com/rss/search?q={}&hl=pt-BR&gl=BR&ceid=BR:pt-419"
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; MundinhoBLNewsBot/1.0)"}
OUT = Path("news.json")
BL_TERMS = (
    "boys love", "boy love", "thai bl", "korean bl", "japanese bl", "chinese bl",
    "taiwanese bl", "danmei", "yaoi", "series y", "série bl", "séries bl",
    "ซีรีส์วาย", "วาย", "bl drama", "bl series", "bl actor", "bl couple",
    "gmmtv", "domundi", "mandee", "change2561", "be on cloud", "me mind y",
    "idol factory", "wabi sabi", "star hunter", "dee hup", "9naa",
    "copy a bangkok", "kongthup", "motive village", "gagaoolala",
    "strongberry", "w-story", "tai lai", "mflow entertainment",
    "bl brasileiro", "criadores bl", "comunidade bl", "fan concert", "fancon",
    "boys' love", "boys’ love"
)
TPOP_TERMS = (
    "t-pop", "tpop", "thai pop", "thai music", "boy group", "girl group",
    "comeback", "music video", "single", "album", "concert", "fancon",
    "jasp.er", "bus because of you i shine", "mindy", "phuwin", "lykn",
    "dice", "proxie", "4eve", "pixxie", "perses", "atlas", "dexx",
    "billkin", "pp krit", "jeff satur", "nont tanont", "clo’ver", "clover"
)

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
            if url.startswith("https://") and ("image" in node.attrib.get("type", "") or any(x in url.lower() for x in (".jpg", ".jpeg", ".png", ".webp"))):
                return url
    desc = get_text(item, ["description"])
    match = re.search(r"""<img[^>]+src=["']([^"']+)""", desc, re.I)
    return match.group(1) if match and match.group(1).startswith("https://") else ""

def page_image_for(url):
    """Busca a imagem editorial OG/Twitter da própria página da notícia."""
    try:
        parsed = urllib.parse.urlparse(url)
        if parsed.scheme != "https" or not parsed.netloc:
            return ""
        if any(host in parsed.netloc.lower() for host in ("instagram.com", "tiktok.com", "x.com", "twitter.com")):
            return ""
        request = urllib.request.Request(url, headers={**HEADERS, "Accept": "text/html"})
        with urllib.request.urlopen(request, timeout=10) as response:
            page = response.read(350000).decode("utf-8", errors="ignore")
            final_url = response.geturl()
        for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
            attrs = dict((key.lower(), html.unescape(value)) for key, value in re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""", tag))
            prop = (attrs.get("property") or attrs.get("name") or "").lower()
            candidate = attrs.get("content", "").strip()
            if prop in ("og:image", "og:image:url", "twitter:image", "twitter:image:src") and candidate:
                candidate = urllib.parse.urljoin(final_url, candidate)
                if candidate.startswith("https://"):
                    return candidate
    except Exception as exc:
        print(f"Imagem da página indisponível ({url}): {exc}")
    return ""

# Imagens devem vir das páginas oficiais das produtoras, nunca de thumbnails aleatórias de portais.
OFFICIAL_IMAGE_SOURCES = {
    "GMMTV": {
        "terms": ("gmmtv", "gmm-tv", "gmm tv"),
        "query": '(site:gmm-tv.com OR site:youtube.com/@gmmtv OR site:youtube.com/channel/UC8BzJM6_VbZTdiNLD4R1jxQ)',
        "hosts": ("gmm-tv.com", "youtube.com"),
    },
    "Domundi": {
        "terms": ("domundi", "mandee work", "mandee"),
        "query": '(site:youtube.com/@DomundiTV OR site:youtube.com/@DMDMUSIC)',
        "hosts": ("youtube.com",),
    },
}

def official_page_image_for(url, company):
    """Só aceita a imagem de uma página pertencente à fonte oficial pesquisada."""
    try:
        request = urllib.request.Request(url, headers={**HEADERS, "Accept": "text/html"})
        with urllib.request.urlopen(request, timeout=12) as response:
            page = response.read(450000).decode("utf-8", errors="ignore")
            final_url = response.geturl()
        host = (urllib.parse.urlparse(final_url).hostname or "").lower()
        allowed = OFFICIAL_IMAGE_SOURCES[company]["hosts"]
        if not any(host == item or host.endswith("." + item) for item in allowed):
            return ""
        # No YouTube, confirma também que a página aponta para o canal oficial pesquisado.
        if host.endswith("youtube.com"):
            marker = page.lower()
            if company == "GMMTV" and not any(x in marker for x in ("gmmtv official", "uc8bzjm6_vbztdinld4r1jxq", "@gmmtv")):
                return ""
            if company == "Domundi" and not any(x in marker for x in ("domundi tv", "@domunditv", "dmd music")):
                return ""
        for tag in re.findall(r"<meta\b[^>]*>", page, re.I):
            attrs = dict((key.lower(), html.unescape(value)) for key, value in re.findall(r"""([\w:-]+)\s*=\s*["']([^"']*)["']""", tag))
            prop = (attrs.get("property") or attrs.get("name") or "").lower()
            candidate = attrs.get("content", "").strip()
            if prop in ("og:image", "og:image:url", "twitter:image", "twitter:image:src") and candidate:
                candidate = urllib.parse.urljoin(final_url, candidate)
                if candidate.startswith("https://"):
                    return candidate
    except Exception as exc:
        print(f"Imagem oficial indisponível ({company}, {url}): {exc}")
    return ""

def official_image_for(article):
    """
    Prioriza artes promocionais identificadas por título para séries conhecidas.
    Isso evita que thumbnails genéricas dos portais substituam os pôsteres corretos.
    """
    identity = " ".join((
        article.get("originalTitle", ""),
        article.get("title", ""),
        article.get("url", ""),
    )).lower()

    title_art = (
        ("gunshot",
         "https://i.ytimg.com/vi/GF-FqoLWYwA/maxresdefault.jpg"),
        ("lovers & gangsters",
         "https://i.ytimg.com/vi/Hyt9K8PMzWc/maxresdefault.jpg"),
        ("lovers and gangsters",
         "https://i.ytimg.com/vi/Hyt9K8PMzWc/maxresdefault.jpg"),
        ("i will always save you",
         "https://boyslovefrance.wordpress.com/wp-content/uploads/2025/11/iwillalwayssaveyou_poster01.jpg"),
        ("the grim lover",
         "https://pbs.twimg.com/media/G_wpS7BXkAELx8s.jpg"),
        ("kiss me, remember",
         "https://image.idntimes.com/post/20251229/iisre7ffq2ahd_5554f48d-536f-4c35-ab3e-b95148e57c86.jpg"),
        ("kiss-me-remember",
         "https://image.idntimes.com/post/20251229/iisre7ffq2ahd_5554f48d-536f-4c35-ab3e-b95148e57c86.jpg"),
    )
    for term, image_url in title_art:
        if term in identity:
            article["imageSource"] = "title_specific_promo_art"
            return image_url

    url = article.get("url", "")
    image_url = page_image_for(url) if url else ""
    if image_url:
        article["imageSource"] = "article_page"
    return image_url

def translate_to_portuguese(text):
    if not text:
        return text
    endpoint = "https://translate.googleapis.com/translate_a/single"
    params = urllib.parse.urlencode({
        "client": "gtx", "sl": "auto", "tl": "pt", "dt": "t", "q": text[:1800]
    })
    url = endpoint + "?" + params
    for attempt in range(3):
        try:
            payload = json.loads(fetch_bytes(url, timeout=18, attempts=1).decode("utf-8"))
            translated = "".join(part[0] for part in payload[0] if part and part[0])
            return translated.strip() or text
        except Exception as exc:
            print(f"Tradução temporariamente indisponível: {exc}")
            if attempt < 2:
                time.sleep(2 ** (attempt + 1))
    return text

def load_bl_titles():
    """Carrega os nomes originais dos BLs da agenda para protegê-los na tradução."""
    try:
        data = json.loads(Path("agenda.json").read_text(encoding="utf-8"))
        return sorted({
            str(item.get("title", "")).strip()
            for item in data.get("titles", [])
            if str(item.get("title", "")).strip()
        }, key=len, reverse=True)
    except (OSError, ValueError, TypeError):
        return []

def translate_title_preserving_bl_names(title, bl_titles):
    """Traduz o restante da manchete sem traduzir nomes de séries BL."""
    if not title:
        return title
    matches = []
    for name in bl_titles:
        for match in re.finditer(re.escape(name), title, re.I):
            matches.append((match.start(), match.end(), match.group(0)))
    matches.sort(key=lambda item: (item[0], -(item[1] - item[0])))
    selected = []
    cursor = 0
    for start, end, original in matches:
        if start < cursor:
            continue
        selected.append((start, end, original))
        cursor = end
    if not selected:
        return translate_to_portuguese(title)
    pieces = []
    cursor = 0
    for start, end, original in selected:
        if start > cursor:
            pieces.append(translate_to_portuguese(title[cursor:start]))
        pieces.append(original)
        cursor = end
    if cursor < len(title):
        pieces.append(translate_to_portuguese(title[cursor:]))
    return "".join(pieces).strip()

def is_relevant(title, summary, category):
    text = (title + " " + summary).lower()
    if category == "CRIADORES BRASIL":
        mentioned_profile = any(handle.lower() in text for handle in CREATOR_HANDLES)
        creator_context = any(term in text for term in (
            "boys love", "boy love", "bl", "dorama", "yaoi", "danmei",
            "série", "series", "ship", "ator", "atriz", "casal"
        ))
        if mentioned_profile:
            return creator_context
        has_bl = any(term in text for term in (
            "boys love", "boy love", "bl brasileiro", "série bl",
            "séries bl", "comunidade bl", "yaoi", "danmei"
        ))
        has_creator = any(term in text for term in (
            "criador", "criadora", "influenciador", "influenciadora",
            "youtuber", "tiktoker", "podcast", "creator", "canal"
        ))
        return has_bl and has_creator
    if category == "T-POP":
        return any(term in text for term in TPOP_TERMS)
    if category.startswith("ENTRETENIMENTO ASIÁTICO"):
        return any(term in text for term in (
            "drama", "lakorn", "actor", "actress", "celebrity", "film", "movie",
            "cinema", "variety show", "reality show", "television", "tv show",
            "casting", "cast", "award", "red carpet", "interview", "director",
            "production", "behind the scenes", "box office", "series", "star",
            "entertainment", "seiyu", "voice actor", "tencent video", "apan"
        ))
    if category in ("BL", "EMPRESAS", "PLATAFORMAS", "REDES SOCIAIS"):
        return any(term in text for term in BL_TERMS)
    return False

def parse_feed(xml_bytes, country, category, default_source):
    root = ET.fromstring(xml_bytes)
    items = root.findall(".//item")
    results = []
    for item in items:
        title = clean(get_text(item, ["title"]))
        desc = clean(get_text(item, ["description", "{http://purl.org/rss/1.0/modules/content/}encoded"]))
        link = get_text(item, ["link"])
        if not title or not link or (default_source not in ("MiKO News", "Boys Love Insider") and not is_relevant(title, desc, category)):
            continue
        source = clean(get_text(item, ["source"])) or default_source
        results.append({
            "originalTitle": title,
            "originalSummary": desc[:700],
            "title": title,
            "summary": desc[:700],
            "url": link,
            "date": parse_date(get_text(item, ["pubDate"])),
            "country": country,
            "category": category,
            "source": source,
            "image": "",
            "translationStatus": "pending",
        })
    return results

def fetch_bytes(url, timeout=20, attempts=3):
    """Consulta fontes com tentativas graduais para contornar falhas transitórias e limites temporários."""
    last_error = None
    for attempt in range(attempts):
        try:
            request = urllib.request.Request(url, headers=HEADERS)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_error = exc
            retry_after = 0
            if isinstance(exc, urllib.error.HTTPError):
                try:
                    retry_after = int(exc.headers.get("Retry-After", "0"))
                except (TypeError, ValueError):
                    retry_after = 0
            if attempt + 1 < attempts:
                delay = min(max(retry_after, 2 ** (attempt + 1)), 30)
                print(f"Nova tentativa em {delay}s para {urllib.parse.urlparse(url).netloc}: {exc}")
                time.sleep(delay)
    raise last_error


def fetch_url(url, country, category, source):
    return parse_feed(fetch_bytes(url), country, category, source)

def main():
    found = {}
    for url, country, category, source in DIRECT_FEEDS:
        try:
            for article in fetch_url(url, country, category, source):
                found.setdefault(article["url"], article)
            print(f"Fonte direta consultada: {source}")
        except Exception as exc:
            print(f"Feed direto indisponível ({source}): {exc}")

    # Divide as buscas em dois grupos: com a execução a cada três horas,
    # todas as consultas são repetidas a cada seis horas (antes: 24 horas).
    # Os feeds diretos continuam sendo consultados em TODA execução.
    slot = int(datetime.now(timezone.utc).timestamp() // (3 * 60 * 60)) % 2
    selected_queries = [(i, item) for i, item in enumerate(QUERIES) if i % 2 == slot]
    print(f"Grupo de buscas {slot + 1}/2: {len(selected_queries)} consultas; cobertura completa a cada 6 horas.")
    query_success = 0
    query_failures = 0
    for index, (query, country, category) in selected_queries:
        try:
            url = BASE.format(urllib.parse.quote(query))
            results = fetch_url(url, country, category, "Google Notícias")
            before = len(found)
            for article in results:
                found.setdefault(article["url"], article)
            query_success += 1
            print(f"Busca OK [{category}/{country}]: {len(results)} resultados, {len(found) - before} links novos.")
            time.sleep(1.2)
        except Exception as exc:
            query_failures += 1
            print(f"Busca indisponível [{category}/{country}] ({query}): {exc}")
    print(f"Resumo das buscas: {query_success} consultas concluídas; {query_failures} falhas; {len(found)} notícias únicas coletadas.");

    # Preserva os dados anteriores para que uma falha temporária da fonte
    # não apague imagens já publicadas nem traduções existentes.
    previous = {}
    try:
        previous_data = json.loads(OUT.read_text(encoding="utf-8"))
        previous = {
            item.get("url"): item
            for item in previous_data.get("articles", [])
            if item.get("url")
        }
    except (OSError, ValueError, TypeError):
        pass

    # Combina os resultados recém-encontrados com notícias anteriores recentes.
    # Assim, cada grupo de buscas complementa o feed em vez de apagar notícias
    # que não foram consultadas nesta execução ou cujas fontes falharam.
    merged = dict(found)
    now = datetime.now(timezone.utc)
    for url, item in previous.items():
        try:
            published = datetime.fromisoformat(str(item.get("date", "")).replace("Z", "+00:00"))
            if published.tzinfo is None:
                published = published.replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            published = now
        if url not in merged and (now - published).days <= 30:
            merged[url] = item
    articles = sorted(merged.values(), key=lambda a: a.get("date", ""), reverse=True)[:100]
    print(f"Notícias novas: {len(found)}; notícias recentes preservadas: {len(articles) - len(found)}.")

    # Se todas as fontes falharem, não substitui o arquivo por uma lista vazia.
    if not articles and previous:
        articles = sorted(previous.values(), key=lambda a: a.get("date", ""), reverse=True)[:100]

    # Busca imagens novas, mas mantém a imagem anterior quando a fonte atual
    # não disponibiliza uma imagem. Vale também para as notícias de T-Pop.
    with ThreadPoolExecutor(max_workers=6) as pool:
        image_urls = list(pool.map(official_image_for, articles))
    for article, image_url in zip(articles, image_urls):
        cached = previous.get(article["url"], {})
        old_image = cached.get("image", "")
        if image_url:
            article["image"] = image_url
        elif old_image.startswith("https://"):
            article["image"] = old_image
            article["imageSource"] = cached.get("imageSource") or "preserved_previous"
        else:
            article["image"] = ""
            article["imageSource"] = ""
    print(f"Imagens encontradas ou preservadas: {sum(1 for article in articles if article.get('image'))}/{len(articles)}")
    # Reaproveita traduções já publicadas para evitar retraduzir o mesmo link em toda execução.

    translated_count = 0
    bl_titles = load_bl_titles()
    for article in articles:
        cached = previous.get(article["url"])
        original_title = (cached or {}).get("originalTitle") or article.get("originalTitle") or article.get("title", "")
        article["originalTitle"] = original_title

        # Atualiza manchetes antigas uma única vez para proteger nomes de BLs.
        if cached and cached.get("titleTranslationVersion") == 2:
            article["title"] = cached.get("title") or original_title
        else:
            article["title"] = translate_title_preserving_bl_names(original_title, bl_titles)
            article["titleTranslationVersion"] = 2

        cached_summary = (cached or {}).get("summary", "")
        summary_has_foreign_script = bool(re.search(r"[\u0E00-\u0E7F\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]", cached_summary))
        if cached_summary and not summary_has_foreign_script:
            article["summary"] = cached_summary
        else:
            article["summary"] = translate_to_portuguese(article.get("originalSummary", "")) if article.get("originalSummary") else ""

        foreign_script = re.search(r"[\u0E00-\u0E7F\u4E00-\u9FFF\u3040-\u30FF\uAC00-\uD7AF]", article["summary"])
        article["translationStatus"] = "fallback" if foreign_script else "translated"
        if article["translationStatus"] == "translated":
            translated_count += 1
        if not cached:
            time.sleep(0.7)

    OUT.write_text(json.dumps({
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "articles": articles
    }, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{len(articles)} notícias relevantes encontradas; {translated_count} traduzidas para português.")
    
if __name__ == "__main__":
    main()
