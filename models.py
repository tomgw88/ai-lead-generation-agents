import uuid
from datetime import datetime

from sqlalchemy import (
    Column, String, Boolean, Integer,
    DateTime, UniqueConstraint
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


class Company(Base):
    """
    Jeden rekord = jeden obiekt wakacyjny.
    Agent 1 tworzy rekord.
    Agent 2 uzupełnia email.
    Agent 3 oznacza email_sent = True.
    """
    __tablename__ = "companies"

    id = Column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4
    )

    # Wypełnia Agent 1
    company_name    = Column(String(255), nullable=False)
    city            = Column(String(100), nullable=True)
    voivodeship     = Column(String(100), nullable=True)
    pkd             = Column(String(20),  nullable=True)
    website         = Column(String(500), nullable=True)
    source          = Column(String(100), nullable=True)
    review_count    = Column(Integer,     nullable=True)
    google_place_id = Column(String(200), nullable=True, unique=True)

    # Wypełnia Agent 2
    email        = Column(String(255), nullable=True)
    phone        = Column(String(50),  nullable=True)
    email_source = Column(String(50),  nullable=True)

    # Zarządza Agent 3
    email_sent    = Column(Boolean,  default=False, nullable=False)
    email_sent_at = Column(DateTime, nullable=True)

    # Metadane
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(
        DateTime,
        default=datetime.utcnow,
        onupdate=datetime.utcnow,
        nullable=False
    )

    # Deduplikacja: ta sama nazwa + miasto = duplikat
    __table_args__ = (
        UniqueConstraint("company_name", "city", name="uq_company_name_city"),
    )

    def __repr__(self) -> str:
        return (
            f"<Company name='{self.company_name}' "
            f"city='{self.city}' email='{self.email}'>"
        )