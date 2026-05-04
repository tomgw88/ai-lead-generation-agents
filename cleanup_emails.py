# cleanup_emails.py
from database import get_session
from models import Company
from sqlalchemy import select

PORTAL_EMAIL_DOMAINS = {
    "e-turysta.pl", "triverna.pl", "noclegowo.pl", "zaklepnocleg.pl",
    "noclegovo.pl", "meteor-turystyka.pl", "niesamowitapolska.eu",
    "posesja.eu", "blueapart.pl", "nadmorzem.com", "noclegi.com",
    "nocowanie.pl", "wakacjon.pl", "e-wczasy.pl", "infoturystyka.pl",
    "baszta.eu", "travelist.pl", "morskadolina.pl",
    "otonoclegi.pl", "iangroup.net", "label-magazine.com",
    "freedom.pl", "comweb.pl",
    # Nowe
    "adresowo.pl",
    "abyhom.pl",
}

PORTAL_EMAILS = {
    "pomoc@e-turysta.pl", "bok@triverna.pl", "bok@noclegowo.pl",
    "bok@zaklepnocleg.pl", "bok@noclegovo.pl", "zlecenia@posesja.eu",
    "biuro@niesamowitapolska.eu", "info@blueapart.pl",
    "domek.szulc@op.pl", "lenski@op.pl", "kontakt@morskadolina.pl",
    "kontakt@travelist.pl", "biuro@baszta.eu",
    "artur.worakomski@baszta.eu", "magdalena.jendrysiak@baszta.eu",
    "bok@otonoclegi.pl",
    "iangroup@iangroup.net",
    "subscription@label-magazine.com",
    "catalog@comweb.pl",
}

# Domeny emaili które są OK — prywatne skrzynki właścicieli
VALID_EMAIL_DOMAINS = {
    "gmail.com", "wp.pl", "onet.pl", "interia.pl", "o2.pl",
    "op.pl", "poczta.fm", "tlen.pl", "gazeta.pl", "yahoo.com",
    "outlook.com", "hotmail.com", "icloud.com",
}


def is_bad_email(email: str) -> bool:
    """Wykrywa emaile portali, zamaskowane i uszkodzone."""
    if not email:
        return True

    email_lower = email.lower().strip()

    # Zamaskowane emaile portali
    if "..." in email_lower:
        return True

    # Brak małpy lub za krótki
    if "@" not in email_lower or len(email_lower) < 6:
        return True

    parts = email_lower.split("@")
    if len(parts) != 2:
        return True

    local, domain = parts[0], parts[1]

    # Uszkodzone — domena bez kropki
    if "." not in domain:
        return True

    # Za krótki local part
    if len(local) < 2:
        return True

    # Znane portale
    if domain in PORTAL_EMAIL_DOMAINS:
        return True
    if email_lower in PORTAL_EMAILS:
        return True

    return False


def cleanup():
    with get_session() as session:
        companies = list(session.scalars(
            select(Company).where(Company.email.isnot(None))
        ).all())

        removed = 0
        kept    = 0

        for company in companies:
            if is_bad_email(company.email):
                print(f"  USUNIĘTY: {company.company_name[:40]:<40} → {company.email}")
                company.email        = None
                company.email_source = None
                removed += 1
            else:
                kept += 1

        session.commit()

    print(f"\nUsunięte:  {removed}")
    print(f"Zachowane: {kept}")


if __name__ == "__main__":
    cleanup()