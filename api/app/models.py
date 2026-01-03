import enum
from datetime import datetime
from sqlalchemy import String, DateTime, ForeignKey, Enum, UniqueConstraint, Integer
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

class BookingStatus(str, enum.Enum):
    reserved = "reserved"
    provisioning = "provisioning"
    ready = "ready"
    failed = "failed"
    destroyed = "destroyed"

class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True, index=True, nullable=True)
    youtube_channel_id: Mapped[str | None] = mapped_column(String(64), unique=False, index=True, nullable=True)
    is_member: Mapped[bool] = mapped_column(default=False)
    member_checked_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


    bookings: Mapped[list["Booking"]] = relationship(back_populates="user")

class Booking(Base):
    __tablename__ = "bookings"
    __table_args__ = (
        UniqueConstraint("starts_at", "ends_at", name="uq_booking_slot"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)

    starts_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    ends_at: Mapped[datetime] = mapped_column(DateTime, index=True)

    status: Mapped[BookingStatus] = mapped_column(Enum(BookingStatus), default=BookingStatus.reserved)
    lab_name: Mapped[str | None] = mapped_column(String(128), nullable=True)

    # Optional: store how to connect
    rdp_host: Mapped[str | None] = mapped_column(String(255), nullable=True)
    rdp_port: Mapped[int | None] = mapped_column(Integer, nullable=True)

    # Optional: guacamole connection identifier
    guac_connection_id: Mapped[str | None] = mapped_column(String(64), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    user: Mapped["User"] = relationship(back_populates="bookings")

    lab_yaml: Mapped[str | None] = mapped_column(String(255), nullable=True)



class CreatorToken(Base):
    __tablename__ = "creator_tokens"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    refresh_token: Mapped[str] = mapped_column(String(512))
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
