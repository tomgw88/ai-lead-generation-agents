import re
import time
import logging
from typing import Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from config import config

logger = logging.getLogger(__name__)

# ── Wzorce regex ─────────────────────────────────────────────

EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]{2,}@[a-zA-Z0-9.\-]{2,}\.[a-zA-Z]{2,6}"
)

IGNORED_EMAIL_DOMAINS = {
    "example.com", "sentry.io", "googleapis.com", "w3.org",
    "schema.org", "facebook.com", "google.com", "wixpress.com",
    "wordpress.com", "png", "jpg", "jpeg", "gif", "svg",
}

IGNORED_EMAIL_KEYWORDS = {
    "noreply", "no-reply", "donotreply", "webmaster",
    "admin@", "info@wordpress", "bounce",
}


def _is_valid_contact_email(email: str) -> bool:
    """
    Sprawdza czy email wygląda jak prawdziwy kontakt właściciela.
    Odrzuca zamaskowane emaile portali (jan...@...teria.pl)
    i emaile serwisowe.
    """
    if not email:
        return False

    email_lower = email.lower().strip()

    # Zamaskowane emaile — portale ukrywają dane właściciela
    # np. "renata.p...@...il.com" zamiast "renata.p@gmail.com"
    if "..." in email_lower:
        return False

    # Musi mieć małpę i domenę
    if "@" not in email_lower:
        return False

    parts = email_lower.split("@")
    if len(parts) != 2:
        return False

    local, domain = parts[0], parts[1]

    # Za krótki local part lub domena
    if len(local) < 2 or len(domain) < 4:
        return False

    # Ogólny minimalny rozmiar
    if len(email_lower) < 8:
        return False

    # Znane domeny portali i systemowe
    if domain in IGNORED_EMAIL_DOMAINS:
        return False

    # Słowa kluczowe serwisowe
    if any(kw in email_lower for kw in IGNORED_EMAIL_KEYWORDS):
        return False

    return True


def _extract_emails_from_text(text: str) -> list[str]:
    """
    Wyciąga wszystkie unikalne emaile z dowolnego tekstu.

    Args:
        text: Surowy tekst strony

    Returns:
        Lista znalezionych, unikalnych emaili.
    """
    found = EMAIL_PATTERN.findall(text)
    valid = []
    seen = set()
    for email in found:
        email_clean = email.lower().strip(".,;:")
        if email_clean not in seen and _is_valid_contact_email(email_clean):
            valid.append(email_clean)
            seen.add(email_clean)
    return valid


def _fetch_page(url: str, session: requests.Session) -> Optional[BeautifulSoup]:
    """
    Pobiera stronę i parsuje HTML.

    Args:
        url:     Adres strony
        session: Sesja requests

    Returns:
        BeautifulSoup lub None jeśli błąd.
    """
    try:
        response = session.get(
            url,
            timeout=config.scraping.request_timeout,
            allow_redirects=True
        )
        response.raise_for_status()
        response.encoding = response.apparent_encoding
        return BeautifulSoup(response.text, "html.parser")

    except requests.exceptions.Timeout:
        logger.debug(f"Timeout: {url}")
        return None
    except requests.exceptions.RequestException as e:
        logger.debug(f"Request error {url}: {e}")
        return None


def _find_contact_links(soup: BeautifulSoup, base_url: str) -> list[str]:
    """
    Szuka linków do podstron kontaktowych na stronie głównej.

    Args:
        soup:     Sparsowana strona główna
        base_url: URL bazowy do budowania pełnych linków

    Returns:
        Lista URL-i podstron kontaktowych.
    """
    contact_keywords = {
        "kontakt", "contact", "o-nas", "o nas", "about",
        "rezerwacja", "reservation", "informacje", "reach"
    }
    found_links = []
    seen_hrefs = set()

    for a_tag in soup.find_all("a", href=True):
        href = a_tag["href"].lower().strip()
        text = a_tag.get_text(strip=True).lower()

        is_contact = (
            any(kw in href for kw in contact_keywords) or
            any(kw in text for kw in contact_keywords)
        )

        if is_contact and href not in seen_hrefs:
            full_url = urljoin(base_url, a_tag["href"])
            if urlparse(full_url).netloc == urlparse(base_url).netloc:
                found_links.append(full_url)
                seen_hrefs.add(href)

    return found_links[:config.scraping.max_contact_pages]


def scrape_email_from_website(website_url: str) -> Optional[str]:
    """
    Odwiedza stronę obiektu i szuka emaila.

    Kolejność:
    1. Tagi mailto na stronie głównej
    2. Regex po tekście strony głównej
    3. Podstrony kontaktowe — mailto i regex

    Args:
        website_url: URL strony właściciela

    Returns:
        Email lub None.
    """
    if not website_url or not website_url.startswith("http"):
        return None

    logger.info(f"Scraping: {website_url}")

    session = requests.Session()
    session.headers.update({"User-Agent": config.scraping.user_agent})

    # ── Strona główna ────────────────────────────────────────
    soup = _fetch_page(website_url, session)
    if not soup:
        return None

    # Szukaj tagów mailto — najczytelniejsze
    for a_tag in soup.find_all("a", href=re.compile(r"^mailto:", re.I)):
        email = a_tag["href"].replace("mailto:", "").split("?")[0].strip()
        if _is_valid_contact_email(email):
            logger.info(f"Found via mailto: {email}")
            return email.lower()

    # Regex po tekście całej strony
    emails = _extract_emails_from_text(soup.get_text(separator=" "))
    if emails:
        logger.info(f"Found via page text: {emails[0]}")
        return emails[0]

    # ── Podstrony kontaktowe ─────────────────────────────────
    for contact_url in _find_contact_links(soup, website_url):
        time.sleep(config.scraping.request_delay)
        contact_soup = _fetch_page(contact_url, session)
        if not contact_soup:
            continue

        for a_tag in contact_soup.find_all("a", href=re.compile(r"^mailto:", re.I)):
            email = a_tag["href"].replace("mailto:", "").split("?")[0].strip()
            if _is_valid_contact_email(email):
                logger.info(f"Found on contact page: {email}")
                return email.lower()

        emails = _extract_emails_from_text(contact_soup.get_text(separator=" "))
        if emails:
            logger.info(f"Found on {contact_url}: {emails[0]}")
            return emails[0]

    logger.debug(f"No email found: {website_url}")
    return None