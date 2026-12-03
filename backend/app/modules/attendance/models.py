from datetime import date, datetime, time

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

STATUSES = ("PRESENT", "LATE", "ABSENT")


class Attendance(Base):
    """One mark per student per class (section meeting on a date).

    Keyed by date + start time rather than the meeting row: section edits recreate meetings,
    and attendance history must survive that.
    """

    __tablename__ = "attendance"
    __table_args__ = (
        UniqueConstraint("registration_id", "class_date", "start_time"),
        CheckConstraint("status IN ('PRESENT','LATE','ABSENT')", name="status"),
        CheckConstraint("source IN ('TEACHER','SELF')", name="source"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    registration_id: Mapped[int] = mapped_column(
        ForeignKey("registrations.registration_id", ondelete="CASCADE"), index=True
    )
    class_date: Mapped[date] = mapped_column(Date)
    start_time: Mapped[time]
    end_time: Mapped[time]
    status: Mapped[str] = mapped_column(String(7))
    # SELF = the student checked in with the teacher's rotating code.
    source: Mapped[str] = mapped_column(String(7), default="TEACHER", server_default="TEACHER")
    marked_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    marked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class CheckInSession(Base):
    """A window in which enrolled students may mark themselves present for one class.

    The 6-digit code is derived from `secret` and the clock, so it is never stored.
    """

    __tablename__ = "attendance_check_ins"
    __table_args__ = (UniqueConstraint("meeting_id", "class_date"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    meeting_id: Mapped[int] = mapped_column(
        ForeignKey("section_meetings.id", ondelete="CASCADE"), index=True
    )
    class_date: Mapped[date] = mapped_column(Date)
    secret: Mapped[str] = mapped_column(String(64))
    opened_by: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    closes_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
