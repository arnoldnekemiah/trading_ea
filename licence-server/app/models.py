"""Tables: licences, activations, checks. No trading data and no credentials are stored."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    MetaData,
    String,
    UniqueConstraint,
    text,
)
from sqlalchemy.engine import Dialect
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import TypeDecorator

NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class UtcDateTime(TypeDecorator[datetime]):
    """A timestamp that is always timezone-aware UTC in Python, whatever the database returns."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime given; use timezone-aware UTC")
        return value.astimezone(UTC)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:  # SQLite drops the offset
            return value.replace(tzinfo=UTC)
        return value.astimezone(UTC)


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Licence(Base):
    __tablename__ = "licences"
    __table_args__ = (CheckConstraint("max_logins >= 1", name="max_logins_positive"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(32), unique=True, index=True)
    note: Mapped[str] = mapped_column(String(255), default="", server_default="")  # customer note or email
    max_logins: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"))
    expires_at: Mapped[datetime] = mapped_column(UtcDateTime)
    revoked_at: Mapped[datetime | None] = mapped_column(UtcDateTime, default=None)
    created_at: Mapped[datetime] = mapped_column(UtcDateTime)

    activations: Mapped[list[Activation]] = relationship(
        back_populates="licence", cascade="all, delete-orphan", order_by="Activation.first_seen"
    )


class Activation(Base):
    """One MT5 account login bound to a licence."""

    __tablename__ = "activations"
    __table_args__ = (UniqueConstraint("licence_id", "login", name="uq_activations_licence_id_login"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    licence_id: Mapped[int] = mapped_column(ForeignKey("licences.id", ondelete="CASCADE"), index=True)
    login: Mapped[int] = mapped_column(BigInteger)
    server: Mapped[str] = mapped_column(String(128))  # the trade server last seen for this login
    first_seen: Mapped[datetime] = mapped_column(UtcDateTime)
    last_seen: Mapped[datetime] = mapped_column(UtcDateTime)

    licence: Mapped[Licence] = relationship(back_populates="activations")


class Check(Base):
    """One row per well-formed call of POST /v1/licence/check."""

    __tablename__ = "checks"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    checked_at: Mapped[datetime] = mapped_column(UtcDateTime, index=True)
    key: Mapped[str] = mapped_column(String(64))  # exactly as sent
    login: Mapped[int] = mapped_column(BigInteger)
    server: Mapped[str] = mapped_column(String(128))
    version: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16))
    ip: Mapped[str] = mapped_column(String(45))
    # The licence the key matched, if any; lets the admin page show the last check of each key.
    licence_id: Mapped[int | None] = mapped_column(
        ForeignKey("licences.id", ondelete="SET NULL"), index=True, default=None
    )
