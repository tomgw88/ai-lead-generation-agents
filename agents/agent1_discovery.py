import logging

from database import save_company
from scrapers.google_maps import run_google_maps_discovery
from scrapers.portal_scraper import scrape_portal

logger = logging.getLogger(__name__)


def run_agent1(use_google_maps: bool = True) -> dict:
    """
    Uruchamia discovery ze wszystkich źródeł i zapisuje do bazy.

    Args:
        use_google_maps: Czy używać Google Maps API

    Returns:
        Słownik: total_found, saved, skipped_duplicates.
    """
    logger.info("=" * 50)
    logger.info("AGENT 1 — DISCOVERY START")
    logger.info("=" * 50)

    all_leads: list[dict] = []

    # ── Źródło 1: Google Maps ────────────────────────────────
    if use_google_maps:
        logger.info("Source: Google Maps Places API")
        maps_leads = run_google_maps_discovery()
        all_leads.extend(maps_leads)
        logger.info(f"Google Maps: {len(maps_leads)} leads")

    # ── Źródło 2: Portale przez Google Search ───────────────
    logger.info("Source: portale noclegowe przez Google Search")
    portal_leads = scrape_portal()
    all_leads.extend(portal_leads)
    logger.info(f"Portale: {len(portal_leads)} leads")

    # ── Zapis do bazy ────────────────────────────────────────
    saved   = 0
    skipped = 0

    for lead in all_leads:
        cleaned = {k: v for k, v in lead.items() if v is not None}
        result = save_company(cleaned)
        if result:
            saved += 1
        else:
            skipped += 1

    stats = {
        "total_found":        len(all_leads),
        "saved":              saved,
        "skipped_duplicates": skipped,
    }

    logger.info(f"AGENT 1 DONE — saved: {saved} | duplicates: {skipped}")
    return stats