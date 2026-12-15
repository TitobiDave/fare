from datetime import datetime, timezone
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from database import get_db
from models import Driver, TripSession

router = APIRouter(prefix="/api/trips", tags=["trips"])


class TripStartRequest(BaseModel):
    driver_id: int
    unit_fare: Decimal | None = None
    seat_capacity: int | None = None


def _format_trip_summary(trip: TripSession) -> dict:
    expected_total = trip.unit_fare * trip.seat_capacity
    cash_seats_remaining = max(trip.seat_capacity - trip.transfer_seats_paid, 0)
    expected_cash_remaining = max(expected_total - trip.transfers_total, Decimal("0.00"))

    return {
        "trip_id": trip.id,
        "driver_id": trip.driver_id,
        "status": trip.status,
        "unit_fare": float(trip.unit_fare),
        "seat_capacity": trip.seat_capacity,
        "transfer_seats_paid": trip.transfer_seats_paid,
        "cash_seats_remaining": cash_seats_remaining,
        "transfers_total": float(trip.transfers_total),
        "expected_cash_remaining": float(expected_cash_remaining),
        "expected_total": float(expected_total),
        "started_at": trip.started_at,
        "ended_at": trip.ended_at,
    }


@router.post("/start", status_code=201)
def start_trip(payload: TripStartRequest, db: Session = Depends(get_db)):
    driver = db.query(Driver).filter(Driver.id == payload.driver_id).first()
    if not driver:
        raise HTTPException(status_code=404, detail="Driver not found")

    # Auto-close any leftover ACTIVE trip so a driver only has one active trip at a time
    active_trip = (
        db.query(TripSession)
        .filter(TripSession.driver_id == driver.id, TripSession.status == "ACTIVE")
        .first()
    )
    if active_trip:
        active_trip.status = "COMPLETED"
        active_trip.ended_at = datetime.now(timezone.utc)

    new_trip = TripSession(
        driver_id=driver.id,
        unit_fare=payload.unit_fare if payload.unit_fare is not None else driver.default_fare,
        seat_capacity=payload.seat_capacity if payload.seat_capacity is not None else driver.seat_capacity,
    )
    db.add(new_trip)
    db.commit()
    db.refresh(new_trip)
    return _format_trip_summary(new_trip)


@router.get("/driver/{driver_id}/active")
def get_active_trip(driver_id: int, db: Session = Depends(get_db)):
    trip = (
        db.query(TripSession)
        .filter(TripSession.driver_id == driver_id, TripSession.status == "ACTIVE")
        .first()
    )
    if not trip:
        raise HTTPException(status_code=404, detail="No active trip for this driver")
    return _format_trip_summary(trip)


@router.post("/{trip_id}/end")
def end_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = db.query(TripSession).filter(TripSession.id == trip_id).first()
    if not trip:
        raise HTTPException(status_code=404, detail="Trip not found")
    if trip.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Trip is already closed")

    trip.status = "COMPLETED"
    trip.ended_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(trip)
    return _format_trip_summary(trip)