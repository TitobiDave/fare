from decimal import Decimal
import os
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from backend.services import broadcaster
from database import get_db
from models import Driver, Transaction, TripSession
from services.novac import verify_transaction

router = APIRouter(prefix="/api/webhook", tags=["webhook"])


@router.post("/")
async def receive_webhook(request: Request, db: Session = Depends(get_db)):
    body = await request.json()
    payload = body.get("data", body)

    reference = payload.get("transactionReference") or payload.get("reference")
    virtual_account = payload.get("virtualAccountNumber") or payload.get("accountNumber")
    raw_amount = payload.get("amount")
    sender_name = payload.get("senderName") or payload.get("customer", {}).get("name")

    if not reference or not virtual_account or raw_amount is None:
        return {"status": "ignored", "reason": "missing_required_fields"}

    # 1. Idempotency check (stop Novac retries from double-counting)
    existing_tx = (
        db.query(Transaction)
        .filter(Transaction.transaction_ref == reference)
        .first()
    )
    if existing_tx:
        return {"status": "already_processed"}

    # 2. Verify directly with Novac (optional bypass for local curl tests)
    if os.getenv("DEV_BYPASS_VERIFY", "false").lower() != "true":
        try:
            verify_res = await verify_transaction(reference)
        except Exception as exc:
            # Return 502 so Novac retries later if its verify API blipped
            raise HTTPException(status_code=502, detail=f"Novac verify failed: {exc}")

        status = str(verify_res.get("status", "")).lower()
        if status not in ("success", "successful"):
            return {"status": "ignored", "reason": f"payment_{status}"}

        # Trust Novac's verified amount over raw webhook payload
        raw_amount = verify_res.get("amount", raw_amount)

    # 3. Match the bus/driver owning this virtual account
    driver = (
        db.query(Driver)
        .filter(Driver.virtual_account_number == virtual_account)
        .first()
    )
    if not driver:
        return {"status": "ignored", "reason": "unknown_virtual_account"}

    # 4. Find ACTIVE trip, or auto-start one if passengers pay before driver taps Start
    trip = (
        db.query(TripSession)
        .filter(TripSession.driver_id == driver.id, TripSession.status == "ACTIVE")
        .first()
    )
    if not trip:
        trip = TripSession(
            driver_id=driver.id,
            unit_fare=driver.default_fare,
            seat_capacity=driver.seat_capacity,
        )
        db.add(trip)
        db.flush()  # Assigns trip.id without committing yet

    # 5. Reconcile fare math using Decimal (never float)
    amount = Decimal(str(raw_amount))
    seats_covered = max(int(amount // trip.unit_fare), 1)

    trip.transfers_total = (trip.transfers_total or Decimal("0.00")) + amount
    trip.transfer_seats_paid = (trip.transfer_seats_paid or 0) + seats_covered

    new_tx = Transaction(
        transaction_ref=reference,
        trip_id=trip.id,
        amount=amount,
        sender_name=sender_name,
    )
    db.add(new_tx)

    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        return {"status": "already_processed"}

    db.refresh(trip)
    await broadcaster.publish(
    driver.id,
    {
        "trip_id": trip.id,
        "transfer_seats_paid": trip.transfer_seats_paid,
        "cash_seats_remaining": cash_seats_left,
        "transfers_total": float(trip.transfers_total),
        "expected_cash_remaining": float(expected_cash_left),
        "tts_message": tts_message,
    },
)

    expected_total = trip.unit_fare * trip.seat_capacity
    cash_seats_left = max(trip.seat_capacity - trip.transfer_seats_paid, 0)
    expected_cash_left = max(expected_total - trip.transfers_total, Decimal("0.00"))

    tts_message = (
        f"{int(amount)} naira received"
        f"{f' from {sender_name}' if sender_name else ''}. "
        f"{trip.transfer_seats_paid} of {trip.seat_capacity} paid. "
        f"{int(expected_cash_left)} naira cash left."
    )

    return {
        "status": "processed",
        "trip_id": trip.id,
        "seats_covered": seats_covered,
        "transfer_seats_paid": trip.transfer_seats_paid,
        "cash_seats_remaining": cash_seats_left,
        "transfers_total": float(trip.transfers_total),
        "expected_cash_remaining": float(expected_cash_left),
        "tts_message": tts_message,
    }