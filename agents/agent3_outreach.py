import smtplib
import time
import logging
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from string import Template

from database import get_companies_pending_outreach, mark_email_sent
from config import config
from models import Company

logger = logging.getLogger(__name__)

# ── Szablony emaila ──────────────────────────────────────────
# Edytuj te teksty żeby dopasować do swojej oferty.

EMAIL_SUBJECT = Template("Współpraca — $company_name")

EMAIL_BODY = Template("""Dzień dobry,

znalazłem Państwa obiekt w $city i chciałem się krótko przedstawić.

Pomagam właścicielom obiektów wakacyjnych z basenem i aneksem kuchennym zwiększyć liczbę rezerwacji poprzez dodatkowe kanały sprzedaży i automatyzację obsługi zapytań.

Czy mogę przesłać krótką informację o możliwościach współpracy? Zajmie to dosłownie 2 minuty.

Z poważaniem,
$sender_name
""")


def _build_message(company: Company) -> MIMEMultipart:
    """
    Buduje spersonalizowaną wiadomość email.

    Args:
        company: Obiekt Company z bazy

    Returns:
        Gotowa wiadomość MIME.
    """
    msg = MIMEMultipart("alternative")
    msg["From"]    = f"{config.email.sender_name} <{config.email.smtp_user}>"
    msg["To"]      = company.email
    msg["Subject"] = EMAIL_SUBJECT.substitute(
        company_name=company.company_name
    )
    body = EMAIL_BODY.substitute(
        company_name=company.company_name,
        city=company.city or "Polsce",
        sender_name=config.email.sender_name,
    )
    msg.attach(MIMEText(body, "plain", "utf-8"))
    return msg


def _send_one(smtp: smtplib.SMTP, company: Company) -> bool:
    """
    Wysyła email do jednej firmy.

    Args:
        smtp:    Aktywne połączenie SMTP
        company: Firma do której wysyłamy

    Returns:
        True jeśli wysłano pomyślnie.
    """
    try:
        msg = _build_message(company)
        smtp.sendmail(
            config.email.smtp_user,
            company.email,
            msg.as_string()
        )
        logger.info(f"Sent → {company.email} ({company.company_name})")
        return True
    except smtplib.SMTPRecipientsRefused:
        logger.warning(f"Rejected: {company.email}")
        return False
    except Exception as e:
        logger.error(f"SMTP error [{company.email}]: {e}")
        return False


def run_agent3(daily_limit: int | None = None) -> dict:
    """
    Wysyła emaile do firm z kolejki (mają email, nie dostały jeszcze wiadomości).

    Args:
        daily_limit: Nadpisuje limit z config. None = użyj config.

    Returns:
        Słownik: sent, failed, total.
    """
    logger.info("=" * 50)
    logger.info("AGENT 3 — OUTREACH START")
    logger.info("=" * 50)

    limit     = daily_limit or config.email.daily_send_limit
    companies = get_companies_pending_outreach(limit=limit)

    if not companies:
        logger.info("No companies pending — done")
        return {"sent": 0, "failed": 0, "total": 0}

    logger.info(f"Sending to {len(companies)} companies")

    sent   = 0
    failed = 0

    try:
        with smtplib.SMTP(config.email.smtp_host, config.email.smtp_port) as smtp:
            smtp.ehlo()
            smtp.starttls()
            smtp.login(config.email.smtp_user, config.email.smtp_password)

            for company in companies:
                success = _send_one(smtp, company)
                if success:
                    mark_email_sent(str(company.id))
                    sent += 1
                else:
                    failed += 1
                time.sleep(config.email.send_delay)

    except smtplib.SMTPAuthenticationError:
        logger.error(
            "SMTP auth failed. "
            "Gmail: włącz 2FA i wygeneruj App Password na myaccount.google.com"
        )
    except smtplib.SMTPException as e:
        logger.error(f"SMTP connection error: {e}")

    logger.info(f"AGENT 3 DONE — sent: {sent} | failed: {failed}")
    return {"sent": sent, "failed": failed, "total": len(companies)}