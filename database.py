import logging
from datetime import datetime
from typing import Optional

from sqlalchemy import create_engine, select, and_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from config import config
from models import Base, Company

logger = logging.getLogger(__name__)

engine = create_engine(config.database.url, pool_pre_ping=True, echo=False)
SessionLocal = sessionmaker(bind=engine, autocommit=False, autoflush=False)


def init_database() -> None:
    """Tworzy tabele jeśli nie istnieją. Wywołaj przy starcie."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database tables initialized.")


def get_session() -> Session:
    """Zwraca nową sesję bazodanową."""
    return SessionLocal()


# ── Zapis ────────────────────────────────────────────────────

def save_company(company_data: dict) -> Optional[Company]:
    """
    Zapisuje firmę. Ignoruje duplikaty (nazwa + miasto).
    Przycina pola tekstowe do limitów kolumn.

    Returns:
        Company jeśli zapisano, None jeśli duplikat lub błąd.
    """
    # Przytnij pola do limitów kolumn — zapobiega DataError
    if company_data.get("website") and len(company_data["website"]) > 490:
        company_data["website"] = company_data["website"][:490]
    if company_data.get("company_name") and len(company_data["company_name"]) > 250:
        company_data["company_name"] = company_data["company_name"][:250]
    if company_data.get("email") and len(company_data["email"]) > 250:
        company_data["email"] = None  # Email 250+ znaków to na pewno błąd

    with get_session() as session:
        company = Company(**company_data)
        try:
            session.add(company)
            session.commit()
            session.refresh(company)
            logger.info(f"Saved: {company.company_name} ({company.city})")
            return company
        except IntegrityError:
            session.rollback()
            logger.debug(f"Duplicate skipped: {company_data.get('company_name')}")
            return None
        except Exception as e:
            session.rollback()
            logger.warning(f"Save error [{company_data.get('company_name')}]: {e}")
            return None


def update_company_email(
    company_id: str,
    email: str,
    email_source: str,
    phone: Optional[str] = None
) -> bool:
    """Uzupełnia email firmy znaleziony przez Agent 2."""
    with get_session() as session:
        company = session.get(Company, company_id)
        if not company:
            return False
        company.email        = email
        company.email_source = email_source
        company.updated_at   = datetime.utcnow()
        if phone:
            company.phone = phone
        session.commit()
        logger.info(f"Email updated: {company.company_name} → {email} [{email_source}]")
        return True


def mark_email_sent(company_id: str) -> bool:
    """Oznacza że email outreachowy został wysłany."""
    with get_session() as session:
        company = session.get(Company, company_id)
        if not company:
            return False
        company.email_sent    = True
        company.email_sent_at = datetime.utcnow()
        session.commit()
        logger.info(f"Marked sent: {company.company_name}")
        return True


# ── Odczyt ───────────────────────────────────────────────────

def get_companies_without_email(limit: int = 100) -> list[Company]:
    """Firmy bez emaila — kolejka dla Agent 2."""
    with get_session() as session:
        stmt = (
            select(Company)
            .where(Company.email.is_(None))
            .order_by(Company.created_at.asc())
            .limit(limit)
        )
        return list(session.scalars(stmt).all())


def get_companies_pending_outreach(limit: int = 50) -> list[Company]:
    """Firmy z emailem, które nie dostały jeszcze wiadomości — kolejka dla Agent 3."""
    with get_session() as session:
        stmt = (
            select(Company)
            .where(
                and_(
                    Company.email.isnot(None),
                    Company.email_sent == False  # noqa: E712
                )
            )
            .order_by(Company.created_at.asc())
            .limit(limit)
        )
        return list(session.scalars(stmt).all())


def get_stats() -> dict:
    """Statystyki pipeline — używane przez /stats endpoint."""
    with get_session() as session:
        total      = session.query(Company).count()
        with_email = session.query(Company).filter(Company.email.isnot(None)).count()
        sent       = session.query(Company).filter(Company.email_sent == True).count()  # noqa
        pending    = session.query(Company).filter(
            Company.email.isnot(None),
            Company.email_sent == False  # noqa
        ).count()

        return {
            "total_companies":  total,
            "with_email":       with_email,
            "email_sent":       sent,
            "pending_outreach": pending,
            "email_hit_rate":   f"{(with_email / total * 100):.1f}%" if total else "0%",
        }