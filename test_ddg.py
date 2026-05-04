# test_ddg.py
import re
import time
import logging
import requests
from ddgs import DDGS
from urllib.parse import urlparse
from bs4 import BeautifulSoup

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")

IGNORED_DOMAINS = {
    "olx.pl", "otodom.pl", "gratka.pl", "domiporta.pl",
    "trovit.pl", "allegro.pl", "gumtree.pl",
    "booking.com", "airbnb.com", "airbnb.pl",
    "tripadvisor.com", "tripadvisor.pl",
    "nocowanie.pl", "e-wczasy.pl", "noclegi.com",
    "wakacjon.pl", "nadmorzem.com", "bialogora.pl",
}

POOL_KEYWORDS    = {"basen", "pool", "pływalnia"}
KITCHEN_KEYWORDS = {"aneks kuchenny", "aneks", "kuchnia"}

EMAIL_PATTERN = re.compile(
    r"[a-zA-Z0-9._%+\-]{2,}@[a-zA-Z0-9.\-]{2,}\.[a-zA-Z]{2,6}"
)

IGNORED_EMAIL_DOMAINS = {
    "example.com", "sentry.io", "googleapis.com", "w3.org",
    "schema.org", "facebook.com", "google.com", "wixpress.com",
}

# Jeśli tytuł zawiera te słowa — to agregator, nie właściciel
AGGREGATOR_SIGNALS = [
    r"\d+\s*ofert",      # "378 ofert"
    r"\d+\s*obiekt",     # "50 obiektów"
    r"\d+\s*nocleg",     # "435 noclegi"
    r"\d+\s*domk",       # "148 domków"
    r"\d+\s*apartament", # "200 apartamentów"
    r"baza noclegowa",
    r"katalog",
]


def is_aggregator(name: str, url: str) -> bool:
    """Sprawdza czy strona to agregator a nie bezpośredni właściciel."""
    text = (name + " " + url).lower()
    for pattern in AGGREGATOR_SIGNALS:
        if re.search(pattern, text):
            return True
    return False


def find_email(soup: BeautifulSoup) -> str | None:
    """Szuka emaila w mailto lub przez regex."""
    for a in soup.find_all("a", href=re.compile(r"^mailto:", re.I)):
        email = a["href"].replace("mailto:", "").split("?")[0].strip().lower()
        domain = email.split("@")[-1] if "@" in email else ""
        if domain not in IGNORED_EMAIL_DOMAINS and len(email) > 6:
            return email
    found = EMAIL_PATTERN.findall(soup.get_text())
    for email in found:
        domain = email.split("@")[-1].lower()
        if domain not in IGNORED_EMAIL_DOMAINS:
            return email.lower()
    return None


session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "pl-PL,pl;q=0.9",
})

REGIONS_TEST = ["pomorskie", "małopolskie", "warmińsko-mazurskie"]

leads = []
seen_urls = set()

for region in REGIONS_TEST:
    query = f"wynajem dom basen aneks kuchenny {region} nocleg wakacyjny"
    print(f"\n{'='*60}")
    print(f"Region: {region}")
    print(f"{'='*60}")

    with DDGS() as ddgs:
        results = list(ddgs.text(
            query,
            region="pl-pl",
            max_results=10
        ))

    for r in results:
        url    = r["href"]
        title  = r.get("title", "")
        domain = urlparse(url).netloc.replace("www.", "")

        if url in seen_urls:
            continue
        seen_urls.add(url)

        # Filtr 1: znane agregatory
        if any(d in domain for d in IGNORED_DOMAINS):
            print(f"[SKIP agregator] {domain}")
            continue

        # Filtr 2: wykryj agregatory po tytule
        if is_aggregator(title, url):
            print(f"[SKIP portal]    {domain} — '{title[:50]}'")
            continue

        print(f"\n[CHECK] {domain}")

        try:
            time.sleep(2.0)
            resp = session.get(
                url,
                timeout=12,
                allow_redirects=True,
                verify=False  # Obsługa złych certyfikatów SSL
            )
            resp.encoding = resp.apparent_encoding
            soup = BeautifulSoup(resp.text, "html.parser")
            text = soup.get_text(separator=" ", strip=True).lower()

            has_pool    = any(kw in text for kw in POOL_KEYWORDS)
            has_kitchen = any(kw in text for kw in KITCHEN_KEYWORDS)

            print(f"  Basen: {has_pool} | Aneks: {has_kitchen}")

            if not has_pool or not has_kitchen:
                print(f"  [SKIP] Brak basenu lub aneksu")
                continue

            h1    = soup.find("h1")
            name  = h1.get_text(strip=True) if h1 else title or domain
            email = find_email(soup)

            # Filtr 3: sprawdź ponownie czy to nie agregator po h1
            if is_aggregator(name, url):
                print(f"  [SKIP] Agregator: '{name[:50]}'")
                continue

            print(f"  Nazwa: {name[:60]}")
            print(f"  Email: {email or 'BRAK — Agent 2 znajdzie'}")

            leads.append({
                "name":   name[:60],
                "domain": domain,
                "email":  email,
                "url":    url,
                "region": region,
            })

        except Exception as e:
            print(f"  [ERROR] {e}")

    time.sleep(2.0)

print(f"\n{'='*60}")
print(f"WYNIK: {len(leads)} leadów z {len(REGIONS_TEST)} regionów")
print(f"{'='*60}")

with_email    = [l for l in leads if l["email"]]
without_email = [l for l in leads if not l["email"]]

print(f"\nZ mailem od razu ({len(with_email)}):")
for l in with_email:
    print(f"  + {l['name']} | {l['email']}")

print(f"\nBez maila — Agent 2 znajdzie ({len(without_email)}):")
for l in without_email:
    print(f"  - {l['name']} | {l['url']}")