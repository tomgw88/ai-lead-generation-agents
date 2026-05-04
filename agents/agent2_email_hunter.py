import time
import logging

from database import get_companies_without_email, update_company_email
from scrapers.website_scraper import scrape_email_from_website
from config import config

logger = logging.getLogger(__name__)


def _try_website(company) -> tuple:
    """Krok 1: scraping strony www właściciela."""
    if not company.website:
        return None, None
    email = scrape_email_from_website(company.website)
    return (email, "website_scrape") if email else (None, None)


# Google Search wyłączony — zbyt agresywny rate limiting
# Zostaje tylko scraping strony www
EMAIL_CASCADE = [
    _try_website,
]


def process_single_company(company) -> bool:
    """
    Próbuje znaleźć email dla jednej firmy.

    Args:
        company: Obiekt Company z bazy

    Returns:
        True jeśli email znaleziony i zapisany.
    """
    logger.info(f"Processing: {company.company_name} | {company.city}")

    for attempt_fn in EMAIL_CASCADE:
        try:
            email, source = attempt_fn(company)
            if email:
                update_company_email(
                    company_id=str(company.id),
                    email=email,
                    email_source=source,
                )
                logger.info(f"[{source}] Found: {email}")
                return True
        except Exception as e:
            logger.debug(f"Error [{company.company_name}]: {e}")
            continue

    logger.debug(f"No email: {company.company_name}")
    return False


def run_agent2(batch_size: int = 100) -> dict:
    """
    Przetwarza kolejkę firm bez emaila — scraping strony www.

    Args:
        batch_size: Ile firm przetworzyć w jednej sesji.

    Returns:
        Słownik: processed, found, not_found, hit_rate.
    """
    logger.info("=" * 50)
    logger.info("AGENT 2 — EMAIL HUNTER START")
    logger.info("=" * 50)

    companies = get_companies_without_email(limit=batch_size)
    logger.info(f"Queue: {len(companies)} firm bez emaila")

    if not companies:
        logger.info("Kolejka pusta")
        return {"processed": 0, "found": 0, "not_found": 0, "hit_rate": "0%"}

    found     = 0
    not_found = 0

    for company in companies:
        success = process_single_company(company)
        if success:
            found += 1
        else:
            not_found += 1

    hit_rate = f"{(found / len(companies) * 100):.1f}%"

    stats = {
        "processed": len(companies),
        "found":     found,
        "not_found": not_found,
        "hit_rate":  hit_rate,
    }

    logger.info(f"AGENT 2 DONE — {found}/{len(companies)} ({hit_rate})")
    return stats