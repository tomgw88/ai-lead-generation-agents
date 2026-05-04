import os
from dataclasses import dataclass, field
from dotenv import load_dotenv

load_dotenv()


@dataclass
class DatabaseConfig:
    url: str = field(
        default_factory=lambda: os.getenv(
            "DATABASE_URL",
            "postgresql://lead_user:haslo@localhost:5432/lead_gen"
        )
    )


@dataclass
class GoogleMapsConfig:
    api_key: str = field(
        default_factory=lambda: os.getenv("GOOGLE_MAPS_API_KEY", "")
    )
    search_queries: list = field(default_factory=lambda: [
        "wynajem dom z basenem aneksem kuchennym",
        "apartament z basenem kuchnią wynajem",
        "domek wakacyjny basen aneks kuchenny",
        "wynajem domu z basenem Polska",
        "nocleg z basenem i aneksem kuchennym",
    ])
    max_reviews: int = 30
    request_delay: float = 0.5


@dataclass
class ScrapingConfig:
    request_delay: float = 2.5
    request_timeout: int = 15
    max_contact_pages: int = 4
    user_agent: str = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
    contact_page_paths: list = field(default_factory=lambda: [
        "/kontakt", "/contact", "/o-nas", "/about",
        "/rezerwacja", "/reservation", "/informacje",
    ])


@dataclass
class GoogleSearchConfig:
    request_delay: float = 5.0
    max_results_per_query: int = 5
    query_templates: list = field(default_factory=lambda: [
        '"{name}" email kontakt',
        '"{name}" "{city}" kontakt email',
        '"{name}" wynajem kontakt',
    ])


@dataclass
class EmailConfig:
    smtp_host: str = field(
        default_factory=lambda: os.getenv("SMTP_HOST", "smtp.gmail.com")
    )
    smtp_port: int = field(
        default_factory=lambda: int(os.getenv("SMTP_PORT", "587"))
    )
    smtp_user: str = field(
        default_factory=lambda: os.getenv("SMTP_USER", "")
    )
    smtp_password: str = field(
        default_factory=lambda: os.getenv("SMTP_PASSWORD", "")
    )
    sender_name: str = field(
        default_factory=lambda: os.getenv("SENDER_NAME", "")
    )
    daily_send_limit: int = 50
    send_delay: float = 4.0


@dataclass
class AppConfig:
    database:      DatabaseConfig     = field(default_factory=DatabaseConfig)
    google_maps:   GoogleMapsConfig   = field(default_factory=GoogleMapsConfig)
    scraping:      ScrapingConfig     = field(default_factory=ScrapingConfig)
    google_search: GoogleSearchConfig = field(default_factory=GoogleSearchConfig)
    email:         EmailConfig        = field(default_factory=EmailConfig)

    def validate(self) -> list[str]:
        missing = []
        if not self.google_maps.api_key:
            missing.append("GOOGLE_MAPS_API_KEY")
        if not self.email.smtp_user:
            missing.append("SMTP_USER")
        if not self.email.smtp_password:
            missing.append("SMTP_PASSWORD")
        if not self.email.sender_name:
            missing.append("SENDER_NAME")
        return missing


config = AppConfig()