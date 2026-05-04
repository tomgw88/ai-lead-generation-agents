import re
import time
import logging
from typing import Optional
from urllib.parse import quote_plus

import requests
from bs4 import BeautifulSoup

from config import config
from scrapers.website_scraper import _extract_emails_from_text

logger = logging.getLogger(__name__)


def _build_search_url(query: str) -> str:
    """
    Buduje URL do Google Search.

    Args:
        query: Fraza wyszukiwania

    Returns:
        Pełny URL Google Search.
    """
    return f"https://www.google.com/search?q={quote_plus(query)}&hl=pl&num=10"


def search_email_via_google(
    company_name: str,
    city: Optional[str] = None
) -> Optional[str]:
    """
    Szuka emaila firmy przez scraping wyników Google.
    Używa opóźnienia 5s — nie banuj nas Google.

    Args:
        company_name: Nazwa obiektu
        city:         Miasto (opcjonalne)

    Returns:
        Znaleziony email lub None.
    """
    session = requests.Session()
    session.headers.update({
        "User-Agent": config.scraping.user_agent,
        "Accept-Language": "pl-PL,pl;q=0.9,en;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    })

    for template in config.google_search.query_templates:
        query = template.format(
            name=company_name,
            city=city or ""
        ).strip()

        logger.debug(f"Google search: {query}")

        try:
            time.sleep(config.google_search.request_delay)
            response = session.get(_build_search_url(query), timeout=15)

            # Google nas blokuje — odczekaj minutę
            if response.status_code == 429:
                logger.warning("Google rate limit — waiting 60s")
                time.sleep(60)
                continue

            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")
            emails = _extract_emails_from_text(soup.get_text(separator=" "))

            if emails:
                # Preferuj email który zawiera fragment nazwy firmy
                name_parts = company_name.lower().split()[:2]
                for email in emails:
                    if any(part in email for part in name_parts):
                        logger.info(f"Google targeted match: {email}")
                        return email
                logger.info(f"Google found: {emails[0]}")
                return emails[0]

        except requests.exceptions.RequestException as e:
            logger.debug(f"Google search error: {e}")
            continue

    return None