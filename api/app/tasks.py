from celery import Celery
from sqlalchemy.orm import Session
from datetime import datetime, timezone, timedelta

from .settings import settings
from .db import SessionLocal
from .models import Booking, BookingStatus, User, CreatorToken
from .labctl import cmd_create, cmd_destroy
from .guac import GuacClient
from .youtube_memberships import build_youtube_client, list_member_channel_ids

celery_app = Celery(
    "labportal",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
)

def _db() -> Session:
    return SessionLocal()

@celery_app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    # Run every 60 seconds
    sender.add_periodic_task(
        60.0,
        tick_bookings.s(),
        name="tick bookings every 60s",
    )

from datetime import datetime, timezone, timedelta

@celery_app.task
def provision_lab(booking_id: int) -> None:
    db = _db()
    try:
        b = db.get(Booking, booking_id)
        if not b:
            return

        now = datetime.now(timezone.utc).replace(tzinfo=None)  # naive UTC

        # Too early (only allow provisioning 10 minutes before start)
        if now < (b.starts_at - timedelta(minutes=10)):
            return

        # Too late / already expired
        if now >= b.ends_at:
            return

        # Already provisioning/ready
        if b.status in (BookingStatus.ready, BookingStatus.provisioning):
            return

        b.status = BookingStatus.provisioning
        if not b.lab_name:
            b.lab_name = f"lab-{b.id}"
        db.commit()

        if not b.lab_yaml:
            b.status = BookingStatus.failed
            db.commit()
            raise RuntimeError("Booking missing lab_yaml")

        res = cmd_create(lab_yaml=b.lab_yaml, run_id=str(b.id))

        print("LABCTL RC:", res.rc)
        print("LABCTL STDOUT:\n", res.stdout)
        print("LABCTL STDERR:\n", res.stderr)

        if not res.ok:
            b.status = BookingStatus.failed
            db.commit()
            return

        # Placeholder connection info (replace later with real VM IP discovery)
        b.rdp_host = None
        b.rdp_port = 3389

        # Optional: Guacamole connection
        try:
            if settings.GUAC_BASE_URL:
                guac = GuacClient()
                hostname = "CHANGE_ME_VM_IP"
                conn = guac.create_rdp_connection(name=b.lab_name, hostname=hostname, port=3389)
                b.guac_connection_id = conn.connection_id
        except Exception:
            pass

        b.status = BookingStatus.ready
        db.commit()

    finally:
        db.close()


@celery_app.task
def teardown_lab(booking_id: int) -> None:
    db = _db()
    try:
        b = db.get(Booking, booking_id)
        if not b or not b.lab_name:
            return

        if b.lab_yaml:
            res = cmd_destroy(b.lab_yaml)

        # even if destroy fails, mark destroyed (or keep failed if you prefer)
        b.status = BookingStatus.destroyed
        db.commit()
    finally:
        db.close()

@celery_app.task
def sync_youtube_memberships() -> None:
    db: Session = SessionLocal()
    try:
        ct = db.query(CreatorToken).order_by(CreatorToken.id.asc()).first()
        if not ct:
            return  # creator not linked yet

        yt = build_youtube_client(ct.refresh_token)

        member_ids = list_member_channel_ids(yt)

        now = datetime.utcnow()
        users = db.query(User).filter(User.youtube_channel_id.isnot(None)).all()
        for u in users:
            u.is_member = (u.youtube_channel_id in member_ids)
            u.member_checked_at = now
        db.commit()
    finally:
        db.close()

@celery_app.on_after_configure.connect
def setup_periodic_tasks(sender, **kwargs):
    sender.add_periodic_task(60.0, tick_bookings.s(), name="tick bookings every 60s")

@celery_app.task
def tick_bookings() -> None:
    db = _db()
    try:
        now = datetime.now(timezone.utc).replace(tzinfo=None)

        # provision upcoming bookings (10 min window)
        upcoming = db.query(Booking).filter(
            Booking.status == BookingStatus.reserved,
            Booking.starts_at <= (now + timedelta(minutes=10)),
            Booking.ends_at > now,
        ).all()
        for b in upcoming:
            provision_lab.delay(b.id)

        # teardown expired bookings
        expired = db.query(Booking).filter(
            Booking.status.in_([BookingStatus.ready, BookingStatus.provisioning]),
            Booking.ends_at <= now,
        ).all()
        for b in expired:
            teardown_lab.delay(b.id)
    finally:
        db.close()
