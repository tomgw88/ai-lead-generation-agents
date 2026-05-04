# scrapers/portal_scraper.py
import re
import time
import logging
from typing import Optional
from urllib.parse import urlparse

import requests
from bs4 import BeautifulSoup
from ddgs import DDGS

from config import config
from scrapers.website_scraper import _is_valid_contact_email

logger = logging.getLogger(__name__)

POOL_KEYWORDS    = {"basen", "pool", "pływalnia"}
KITCHEN_KEYWORDS = {"aneks kuchenny", "aneks", "kuchnia", "kuchenka"}

EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]{2,}@[a-zA-Z0-9.\-]{2,}\.[a-zA-Z]{2,6}"
)

PORTAL_CONFIGS = {"portale": None}  # Kompatybilność z agent1

POLISH_REGIONS = [
    "dolnośląskie", "małopolskie", "mazowieckie", "pomorskie",
    "warmińsko-mazurskie", "podkarpackie", "lubelskie", "śląskie",
    "zachodniopomorskie", "wielkopolskie", "kujawsko-pomorskie",
    "świętokrzyskie", "opolskie", "lubuskie", "łódzkie", "podlaskie",
]

IGNORED_DOMAINS = {
    "olx.pl", "otodom.pl", "gratka.pl", "domiporta.pl",
    "trovit.pl", "allegro.pl", "gumtree.pl",
    "booking.com", "airbnb.com", "airbnb.pl",
    "tripadvisor.com", "tripadvisor.pl",
    "expedia.com", "hotels.com",
    "meteor-turystyka.pl", "e-turysta.pl",
    "nocowanie.pl", "e-wczasy.pl", "noclegi.com",
    "wakacjon.pl", "nadmorzem.com",
    "noclegovo.pl", "noclegowo.pl",
    "infoturystyka.pl", "cozycozy.com",
    "interhome.pl", "wikipedia.org",
    "mitula.com.pl", "posesja.eu",
    "niesamowitapolska.eu", "baszta.eu",
    "travelist.pl", "noclegowo.pl",
    # Portale które też agregują
    "noclegi-polska.pl", "turystyka.pl",
    "wczasy.pl", "hotele.pl",
}

# Sygnały że strona to agregator a nie właściciel
AGGREGATOR_PATTERNS = [
    r"\d+\s*ofert",
    r"\d+\s*obiekt",
    r"\d+\s*nocleg",
    r"\d+\s*domk",
    r"\d+\s*apartament",
    r"baza noclegowa",
    r"katalog nocleg",
    r"porównaj ceny",
]

SEARCH_QUERIES = [
    # Szukaj stron z kontaktem bezpośrednim
    "dom wakacyjny basen aneks kuchenny {region} rezerwacja kontakt",
    "wynajem prywatny dom basen {region} kontakt email",
    "domek letniskowy prywatny basen aneks {region} właściciel",
    "apartament prywatny basen aneks kuchenny {region} rezerwacja",
    # Szukaj konkretnych lokalizacji turystycznych
    "dom wynajem basen aneks kuchenny Mazury właściciel",
    "dom wynajem basen aneks kuchenny Zakopane właściciel",
    "dom wynajem basen aneks kuchenny Karpacz właściciel",
    "dom wynajem basen aneks kuchenny Bieszczady właściciel",
    "dom wynajem basen aneks kuchenny Trójmiasto właściciel",
    "dom wynajem basen aneks kuchenny Kołobrzeg właściciel",
    "dom wynajem basen aneks kuchenny Sopot właściciel",
    "dom wynajem basen aneks kuchenny Wisła właściciel",
]


def _is_aggregator(text: str) -> bool:
    """
    Wykrywa czy strona to agregator (wiele ofert) zamiast
    bezpośrednia strona właściciela obiektu.

    Args:
        text: Tekst do sprawdzenia (tytuł, h1, URL)

    Returns:
        True jeśli wygląda na agregator.
    """
    text_lower = text.lower()
    return any(re.search(p, text_lower) for p in AGGREGATOR_PATTERNS)


def _find_email(soup: BeautifulSoup) -> Optional[str]:
    """
    Szuka emaila — odrzuca zamaskowane i serwisowe.
    """
    for a in soup.find_all("a", href=re.compile(r"^mailto:", re.I)):
        email = a["href"].replace("mailto:", "").split("?")[0].strip().lower()
        # Odrzuć zamaskowane emaile portali
        if "..." in email:
            continue
        if _is_valid_contact_email(email):
            return email

    full_text = soup.get_text(separator=" ")
    for email in EMAIL_PATTERN.findall(full_text):
        email_clean = email.lower().strip(".,;:")
        if "..." in email_clean:
            continue
        if _is_valid_contact_email(email_clean):
            return email_clean

    return None


def _fetch_page(url: str, session: requests.Session) -> Optional[BeautifulSoup]:
    """
    Pobiera stronę z obsługą złych certyfikatów SSL.

    Args:
        url:     URL strony
        session: Sesja HTTP

    Returns:
        BeautifulSoup lub None.
    """
    try:
        r = session.get(
            url,
            timeout=config.scraping.request_timeout,
            allow_redirects=True,
            verify=False  # Obsługa stron z nieprawidłowym SSL
        )
        r.raise_for_status()
        r.encoding = r.apparent_encoding
        return BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        logger.debug(f"Fetch error {url}: {e}")
        return None


def _ddg_search(query: str) -> list[str]:
    """
    Wyszukuje przez DDG API i filtruje agregatory oraz reklamy.

    Args:
        query: Fraza wyszukiwania

    Returns:
        Lista URL-i po filtrowaniu.
    """
    # Domeny reklamowe i przekierowania — zawsze ignoruj
    AD_SIGNALS = ["bing.com/aclick", "bing.com/ck", "ad.doubleclick", "googleadservices"]

    try:
        with DDGS() as ddgs:
            results = list(ddgs.text(
                query,
                region="pl-pl",
                safesearch="off",
                max_results=10
            ))

        urls = []
        for r in results:
            href   = r.get("href", "")
            title  = r.get("title", "")
            domain = urlparse(href).netloc.replace("www.", "")

            if not href.startswith("http"):
                continue
            # Filtr: znane agregatory i portale
            if any(d in domain for d in IGNORED_DOMAINS):
                continue
            # Filtr: reklamy i przekierowania
            if any(ad in href for ad in AD_SIGNALS):
                continue
            # Filtr: URL za długi (reklamy mają często 700+ znaków)
            if len(href) > 300:
                logger.debug(f"Skip długi URL ({len(href)} znaków): {domain}")
                continue
            # Filtr: agregatory po tytule
            if _is_aggregator(title):
                continue

            urls.append(href)

        return urls

    except Exception as e:
        logger.debug(f"DDG error: {e}")
        return []


def _parse_page(
    url: str,
    soup: BeautifulSoup,
    region: str
) -> Optional[dict]:
    """
    Wyciąga dane leada z pojedynczej strony obiektu.

    Args:
        url:    URL strony
        soup:   Sparsowany HTML
        region: Województwo (kontekst wyszukiwania)

    Returns:
        Słownik z danymi lub None.
    """
    text_lower = soup.get_text(separator=" ", strip=True).lower()

    # Warunek konieczny: basen I aneks kuchenny
    has_pool    = any(kw in text_lower for kw in POOL_KEYWORDS)
    has_kitchen = any(kw in text_lower for kw in KITCHEN_KEYWORDS)
    if not has_pool or not has_kitchen:
        return None

    # Nazwa: h1 > h2 > title
    name = None
    for tag in ["h1", "h2"]:
        el = soup.find(tag)
        if el:
            t = el.get_text(strip=True)
            if len(t) > 3:
                name = t
                break
    if not name:
        title_el = soup.find("title")
        if title_el:
            name = title_el.get_text(strip=True).split("|")[0].split("-")[0].strip()
    if not name or len(name) < 3:
        return None

    # Odrzuć agregatory wykryte po h1
    if _is_aggregator(name):
        logger.debug(f"Skip agregator h1: {name}")
        return None

    # Liczba opinii — odrzuć > 30
    review_count = None
    for pattern in [r"(\d+)\s*opini", r"(\d+)\s*ocen", r"(\d+)\s*recenzj"]:
        m = re.search(pattern, text_lower)
        if m:
            review_count = int(m.group(1))
            break
    if review_count and review_count > config.google_maps.max_reviews:
        logger.debug(f"Skip {name}: {review_count} opinii > 30")
        return None

    email  = _find_email(soup)
    source = urlparse(url).netloc.replace("www.", "").split(".")[0]

    return {
        "company_name": name[:255],
        "city":         None,
        "voivodeship":  region,
        "pkd":          "55.20.Z",
        "website":      url,
        "email":        email,
        "email_source": f"{source}_portal" if email else None,
        "review_count": review_count,
        "source":       source,
    }


def scrape_portal(portal_key: str = None) -> list[dict]:
    """
    Przeszukuje całą Polskę przez DDG szukając obiektów
    wakacyjnych z basenem i aneksem kuchennym.

    Args:
        portal_key: Nieużywany — zachowany dla kompatybilności.

    Returns:
        Lista leadów gotowych do zapisu w bazie.
    """
    # Wyłącz ostrzeżenia SSL — mamy verify=False
    import urllib3
    urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

    session = requests.Session()
    session.headers.update({
        "User-Agent": config.scraping.user_agent,
        "Accept-Language": "pl-PL,pl;q=0.9",
    })

    all_results = []
    seen_urls   = set()

    for region in POLISH_REGIONS:
        for query_template in SEARCH_QUERIES:
            query = query_template.format(region=region)
            logger.info(f"DDG: {region} — {query_template.split()[0]}")

            urls = _ddg_search(query)
            logger.info(f"  → {len(urls)} URL-i")

            for url in urls:
                if url in seen_urls:
                    continue
                seen_urls.add(url)

                time.sleep(config.scraping.request_delay)
                soup = _fetch_page(url, session)
                if not soup:
                    continue

                result = _parse_page(url, soup, region)
                if result:
                    all_results.append(result)
                    logger.info(
                        f"  LEAD: {result['company_name'][:40]} "
                        f"| email={result['email'] or 'brak'}"
                    )

            time.sleep(1.5)

    logger.info(f"Portals total: {len(all_results)} valid leads")
    return all_results