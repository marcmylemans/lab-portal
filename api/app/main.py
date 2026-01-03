from datetime import datetime, timedelta
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from pydantic import BaseModel

from .db import Base, engine, get_db
from .models import User, Booking, BookingStatus
from .schemas import RegisterIn, LoginIn, TokenOut, BookingCreateIn, BookingOut
from .auth import hash_password, verify_password, create_access_token, get_current_user
from .google_oauth import get_auth_url, exchange_code_for_user
from .tasks import provision_lab, teardown_lab
from .settings import settings

app = FastAPI(title="Lab Portal MVP")
app.mount("/app", StaticFiles(directory="app/frontend", html=True), name="frontend")

class GoogleCallbackIn(BaseModel):
    code: str
    state: str | None = None

@app.on_event("startup")
def startup():
    # MVP: auto-create tables (swap to Alembic later)
    Base.metadata.create_all(bind=engine)

@app.get("/")
def root():
    return {"ok": True, "message": "Lab Portal API is running. Use /docs"}


@app.get("/health")
def health():
    return {"ok": True}

# ------------------ Auth ------------------

@app.post("/auth/register", response_model=TokenOut)
def register(payload: RegisterIn, db: Session = Depends(get_db)):
    exists = db.query(User).filter(User.email == payload.email).first()
    if exists:
        raise HTTPException(400, "Email already registered")

    u = User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(u)
    db.commit()
    db.refresh(u)

    return TokenOut(access_token=create_access_token(u.id))

@app.post("/auth/login", response_model=TokenOut)
def login(payload: LoginIn, db: Session = Depends(get_db)):
    u = db.query(User).filter(User.email == payload.email).first()
    if not u or not verify_password(payload.password, u.password_hash):
        raise HTTPException(401, "Invalid credentials")
    return TokenOut(access_token=create_access_token(u.id))

# ------------------ Booking ------------------

def _normalize_to_utc_naive(dt: datetime) -> datetime:
    # MVP: store naive UTC
    if dt.tzinfo:
        return dt.astimezone(tz=dt.tzinfo).replace(tzinfo=None)
    return dt

from fastapi import HTTPException
from datetime import timedelta

@app.post("/bookings", response_model=BookingOut)
def create_booking(
    payload: BookingCreateIn,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    # --- YouTube membership gate ---
    if not user.is_member and not settings.DEV_BYPASS_MEMBERSHIP:
        raise HTTPException(
            status_code=403,
            detail="Active YouTube channel membership required to book a lab"
        )

    starts = _normalize_to_utc_naive(payload.starts_at)
    ends = starts + timedelta(hours=4)

    # enforce "one lab at a time" on this node
    overlap = db.query(Booking).filter(
        Booking.status.in_([
            BookingStatus.reserved,
            BookingStatus.provisioning,
            BookingStatus.ready
        ]),
        Booking.starts_at < ends,
        Booking.ends_at > starts,
    ).first()

    if overlap:
        raise HTTPException(
            status_code=409,
            detail="Slot overlaps with an existing booking"
        )

    b = Booking(
        user_id=user.id,
        starts_at=starts,
        ends_at=ends,
        status=BookingStatus.reserved,
        lab_yaml="/labctl/labs/lab-001/lab.yaml",  # default lab
    )
    db.add(b)
    db.commit()
    db.refresh(b)

    return BookingOut.model_validate(b)


@app.get("/bookings/me", response_model=list[BookingOut])
def my_bookings(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    items = db.query(Booking).filter(Booking.user_id == user.id).order_by(Booking.starts_at.desc()).all()
    out: list[BookingOut] = []
    for b in items:
        open_url = None
        if b.guac_connection_id and settings.GUAC_BASE_URL:
            open_url = f"{settings.GUAC_BASE_URL.rstrip('/')}/#/client/{b.guac_connection_id}"
        out.append(BookingOut(
            id=b.id,
            starts_at=b.starts_at,
            ends_at=b.ends_at,
            status=b.status.value,
            lab_name=b.lab_name,
            open_lab_url=open_url
        ))
    return out

@app.post("/bookings/{booking_id}/start", response_model=BookingOut)
def start_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    b = db.get(Booking, booking_id)
    if not b or b.user_id != user.id:
        raise HTTPException(404, "Booking not found")

    now = datetime.utcnow()
    if now < b.starts_at - timedelta(minutes=10):
        raise HTTPException(400, "Too early to start (allowed: 10 minutes before start)")

    # enqueue provisioning
    provision_lab.delay(b.id)

    open_url = None
    if b.guac_connection_id and settings.GUAC_BASE_URL:
        open_url = f"{settings.GUAC_BASE_URL.rstrip('/')}/#/client/{b.guac_connection_id}"
    return BookingOut(
        id=b.id,
        starts_at=b.starts_at,
        ends_at=b.ends_at,
        status=b.status.value,
        lab_name=b.lab_name,
        open_lab_url=open_url
    )

@app.post("/bookings/{booking_id}/stop", response_model=BookingOut)
def stop_booking(
    booking_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    b = db.get(Booking, booking_id)
    if not b or b.user_id != user.id:
        raise HTTPException(404, "Booking not found")

    teardown_lab.delay(b.id)

    open_url = None
    if b.guac_connection_id and settings.GUAC_BASE_URL:
        open_url = f"{settings.GUAC_BASE_URL.rstrip('/')}/#/client/{b.guac_connection_id}"
    return BookingOut(
        id=b.id,
        starts_at=b.starts_at,
        ends_at=b.ends_at,
        status=b.status.value,
        lab_name=b.lab_name,
        open_lab_url=open_url
    )

@app.get("/auth/google/url")
def google_url():
    url, state = get_auth_url()
    return {"url": url, "state": state}

@app.get("/auth/google/callback")
def google_callback_get(
    code: str = Query(...),
    state: str | None = Query(None),
    db: Session = Depends(get_db),
):
    # Reuse your existing logic
    gu = exchange_code_for_user(code, None)

    u = db.query(User).filter(User.email == gu.email).first()
    if not u:
        u = User(email=gu.email, password_hash="__google__")
        db.add(u)
        db.commit()
        db.refresh(u)

    token = create_access_token(u.id)

    # Option 1 (simple): redirect to frontend with token in URL fragment (not sent to server)
    return RedirectResponse(url=f"/app/#token={token}")