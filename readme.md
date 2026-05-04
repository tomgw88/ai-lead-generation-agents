# AI Lead Generation System 🤖

Automatyczny system 3 agentów AI do pozyskiwania leadów 
dla obiektów wakacyjnych z basenem i aneksem kuchennym w Polsce.

## Co robi system

| Agent | Zadanie | Technologie |
|-------|---------|-------------|
| Agent 1 — Discovery | Przeszukuje Google Maps i portale noclegowe | Google Places API, DDG Search |
| Agent 2 — Email Hunter | Odwiedza strony właścicieli i wyciąga emaile | Requests, BeautifulSoup, Regex |
| Agent 3 — Outreach | Wysyła spersonalizowane maile | SMTP, Gmail |

## Rezultaty

- 450+ firm zebranych automatycznie
- 75 czystych emaili właścicieli obiektów
- Hit rate emaili: ~33%
- Czas działania: 1 dzień

## Stack techniczny

- **Backend:** Python 3.12, FastAPI
- **Baza danych:** PostgreSQL, SQLAlchemy ORM
- **Scraping:** Requests, BeautifulSoup4, Regex
- **Wyszukiwanie:** Google Maps Places API, DuckDuckGo Search
- **Email:** SMTP (Gmail)
- **Scheduler:** APScheduler
- **Export:** OpenPyXL (Excel)

## Architektura
agents/
├── agent1_discovery.py      # Multi-source lead finder
├── agent2_email_hunter.py   # Email cascade hunter
└── agent3_outreach.py       # Personalized email sender
scrapers/
├── google_maps.py           # Google Places API
├── portal_scraper.py        # DDG + Polish portals
├── website_scraper.py       # Email extraction
└── google_search_scraper.py # Google fallback
database.py                  # PostgreSQL + SQLAlchemy
config.py                    # Centralized configuration
main.py                      # FastAPI REST API
scheduler.py                 # Automated scheduling

## Uruchomienie

```bash
# Instalacja
pip install -r requirements.txt

# Konfiguracja
cp .env.example .env
# Uzupełnij klucze API w .env

# Inicjalizacja bazy
python -c "from database import init_database; init_database()"

# Uruchomienie agentów
python -c "from agents.agent1_discovery import run_agent1; run_agent1()"
python -c "from agents.agent2_email_hunter import run_agent2; run_agent2()"
python -c "from agents.agent3_outreach import run_agent3; run_agent3()"

# Lub przez API
uvicorn main:app --reload --port 8000
```

## API Endpoints

| Endpoint | Metoda | Opis |
|----------|--------|------|
| `/stats` | GET | Statystyki pipeline |
| `/run/agent1` | POST | Uruchom discovery |
| `/run/agent2` | POST | Uruchom email hunter |
| `/run/agent3` | POST | Uruchom outreach |
| `/run/all` | POST | Pełny pipeline |
| `/docs` | GET | Swagger UI |