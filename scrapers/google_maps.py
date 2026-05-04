# scrapers/google_maps.py
import time
import logging
from typing import Optional
import requests
from config import config

logger = logging.getLogger(__name__)

POLISH_REGIONS = [
    "dolnośląskie", "małopolskie", "mazowieckie", "pomorskie",
    "warmińsko-mazurskie", "podkarpackie", "lubelskie", "śląskie",
    "zachodniopomorskie", "wielkopolskie", "kujawsko-pomorskie",
    "świętokrzyskie", "opolskie", "lubuskie", "łódzkie", "podlaskie",
]

SEARCH_QUERIES = [
    "dom wynajem basen aneks kuchenny",
    "apartament wynajem basen aneks kuchenny",
    "domek letniskowy basen aneks kuchenny",
]


def _text_search(query: str, api_key: str) -> list[dict]:
    """
    Wywołuje Google Places Text Search API bezpośrednio przez HTTP.

    Args:
        query:   Fraza wyszukiwania
        api_key: Klucz API Google

    Returns:
        Lista surowych wyników z API.
    """
    url = "https://maps.googleapis.com/maps/api/place/textsearch/json"
    params = {
        "query":    query,
        "language": "pl",
        "key":      api_key,
    }

    try:
        response = requests.get(url, params=params, timeout=15)
        data     = response.json()
        status   = data.get("status")

        if status == "OK":
            return data.get("results", [])
        elif status == "ZERO_RESULTS":
            logger.debug(f"No results for: {query}")
            return []
        else:
            logger.warning(f"Places API status: {status} for '{query}'")
            return []

    except Exception as e:
        logger.error(f"Places API error: {e}")
        return []


def _get_place_details(place_id: str, api_key: str) -> dict:
    """
    Pobiera szczegóły miejsca — stronę www i telefon.

    Args:
        place_id: Google Place ID
        api_key:  Klucz API

    Returns:
        Słownik ze szczegółami lub pusty dict.
    """
    url = "https://maps.googleapis.com/maps/api/place/details/json"
    params = {
        "place_id": place_id,
        "fields":   "website,formatted_phone_number",
        "language": "pl",
        "key":      api_key,
    }

    try:
        response = requests.get(url, params=params, timeout=10)
        data     = response.json()
        if data.get("status") == "OK":
            return data.get("result", {})
        return {}
    except Exception:
        return {}


def _parse_place(place: dict, region: str, details: dict = None) -> Optional[dict]:
    """
    Konwertuje wynik Places API na słownik do bazy.

    Args:
        place:   Surowy wynik z Text Search
        region:  Województwo
        details: Szczegóły miejsca (website, phone)

    Returns:
        Słownik lub None jeśli za dużo opinii.
    """
    review_count = place.get("user_ratings_total", 0)
    if review_count > config.google_maps.max_reviews:
        return None

    name = place.get("name", "").strip()
    if not name:
        return None

    # Adres — wyciągnij miasto z formatted_address
    address = place.get("formatted_address", "")
    city    = None
    if address:
        parts = address.split(",")
        # Format: "Ulica, Miasto, Polska"
        if len(parts) >= 2:
            city = parts[-2].strip()
            # Usuń kod pocztowy jeśli jest
            city = " ".join(
                w for w in city.split()
                if not w[:2].isdigit()
            ).strip()

    website = None
    phone   = None
    if details:
        website = details.get("website")
        phone   = details.get("formatted_phone_number")

    return {
        "company_name":    name,
        "city":            city,
        "voivodeship":     region,
        "pkd":             "55.20.Z",
        "website":         website,
        "phone":           phone,
        "email":           None,
        "email_source":    None,
        "review_count":    review_count,
        "google_place_id": place.get("place_id"),
        "source":          "google_maps",
    }


def run_google_maps_discovery() -> list[dict]:
    """
    Pełne przeszukanie Google Maps Text Search.
    Dla każdego znalezionego miejsca pobiera szczegóły (website, phone).

    Returns:
        Lista unikalnych obiektów gotowych do zapisu.
    """
    api_key = config.google_maps.api_key
    if not api_key:
        logger.warning("GOOGLE_MAPS_API_KEY not set — skipping")
        return []

    all_results    = []
    seen_place_ids = set()

    for region in POLISH_REGIONS:
        for query in SEARCH_QUERIES:
            full_query = f"{query} {region} Polska"
            logger.info(f"Maps: '{query}' — {region}")

            places = _text_search(full_query, api_key)
            logger.info(f"  → {len(places)} wyników")

            for place in places:
                place_id = place.get("place_id")
                if not place_id or place_id in seen_place_ids:
                    continue
                seen_place_ids.add(place_id)

                # Pobierz szczegóły — website i telefon
                time.sleep(0.3)
                details = _get_place_details(place_id, api_key)

                parsed = _parse_place(place, region, details)
                if parsed:
                    all_results.append(parsed)
                    logger.info(
                        f"  LEAD: {parsed['company_name']} "
                        f"| {parsed['city']} "
                        f"| web={bool(parsed['website'])}"
                    )

            time.sleep(config.google_maps.request_delay)

    logger.info(f"Google Maps total: {len(all_results)} unique places")
    return all_results