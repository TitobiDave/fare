import asyncio
import uuid
from decimal import Decimal
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.services import broadcaster
from database import get_db
from models import Driver, TripSession
from schemas import FareSettingsRequest, FareSettingsResponse
from security import get_session_driver_id
from services.novac import (
    create_virtual_acct,
    initiate_payout,
    verify_settlement_account,
)

router = APIRouter(prefix="/api/driver", tags=["driver"])


class VirtualAccountRequest(BaseModel):
    bvn: str | None = None
    phone_number: str | None = None


class PayoutRequest(BaseModel):
    account_number: str
    bank_code: str
    amount: Decimal


def get_authenticated_driver(request: Request, db: Session) -> Driver:
    driver = db.get(Driver, get_session_driver_id(request))
    if not driver:
        raise HTTPException(
            status_code=401,
            detail="Your session has expired. Please sign in again.",
        )
    return driver


@router.get("/me")
def get_driver_profile(
    request: Request,
    db: Session = Depends(get_db),
):
    driver = get_authenticated_driver(request, db)
    active_trip = (
        db.query(TripSession)
        .filter(TripSession.driver_id == driver.id, TripSession.status == "ACTIVE")
        .first()
    )
    return {
        "id": driver.id,
        "name": getattr(driver, "name", None),
        "route_name": driver.route_name,
        "fare_amount": float(driver.fare_amount) if driver.fare_amount else 0.0,
        "virtual_account_number": getattr(driver, "virtual_account_number", None),
        "bank_name": getattr(driver, "bank_name", "Novac / Providus"),
        "active_trip_id": active_trip.id if active_trip else None,
    }


@router.get("/settings", response_model=FareSettingsResponse)
def get_settings(
    request: Request,
    db: Session = Depends(get_db),
) -> FareSettingsResponse:
    driver = get_authenticated_driver(request, db)
    return FareSettingsResponse(
        route_name=driver.route_name,
        fare_amount=driver.fare_amount,
    )


@router.put("/settings", response_model=FareSettingsResponse)
def update_settings(
    payload: FareSettingsRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> FareSettingsResponse:
    driver = get_authenticated_driver(request, db)
    driver.route_name = payload.route_name
    driver.fare_amount = payload.fare_amount
    db.commit()
    return FareSettingsResponse(
        route_name=driver.route_name,
        fare_amount=driver.fare_amount,
    )


@router.post("/virtual-account")
async def generate_driver_virtual_account(
    payload: VirtualAccountRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    driver = get_authenticated_driver(request, db)

    # Return existing NUBAN immediately if already generated
    existing_acct = getattr(driver, "virtual_account_number", None)
    if existing_acct:
        return {
            "status": "exists",
            "virtual_account_number": existing_acct,
        }

    novac_payload = {
        "accountName": getattr(driver, "name", f"Bus Driver {driver.id}"),
        "reference": f"DRV-{driver.id}-{uuid.uuid4().hex[:8]}",
    }
    if payload.bvn:
        novac_payload["bvn"] = payload.bvn
    if payload.phone_number:
        novac_payload["phoneNumber"] = payload.phone_number

    try:
        account_number = await create_virtual_acct(novac_payload)
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=str(exc))

    if not account_number:
        raise HTTPException(
            status_code=502,
            detail="Novac did not return an account number.",
        )

    driver.virtual_account_number = account_number
    db.commit()

    return {
        "status": "created",
        "virtual_account_number": account_number,
    }


@router.post("/payout")
async def cash_out_to_bank(
    payload: PayoutRequest,
    request: Request,
    db: Session = Depends(get_db),
):
    driver = get_authenticated_driver(request, db)

    if payload.amount <= Decimal("0"):
        raise HTTPException(status_code=400, detail="Payout amount must be greater than zero.")

    # 1. Verify destination account (e.g., driver's OPay / commercial bank)
    try:
        verified_acct = await verify_settlement_account(
            {
                "accountNumber": payload.account_number,
                "bankCode": payload.bank_code,
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Account verification failed: {exc}")

    # 2. Initiate Novac transfer
    transfer_ref = f"PAYOUT-{driver.id}-{uuid.uuid4().hex[:10]}"
    try:
        transfer_res = await initiate_payout(
            {
                "amount": float(payload.amount),
                "accountNumber": payload.account_number,
                "bankCode": payload.bank_code,
                "accountName": verified_acct.get("accountName", getattr(driver, "name", "Driver")),
                "reference": transfer_ref,
                "narration": f"Fare settlement - {driver.route_name or 'Campus Transit'}",
            }
        )
    except ValueError as exc:
        raise HTTPException(status_code=502, detail=f"Payout failed: {exc}")

    return {
        "status": "initiated",
        "reference": transfer_ref,
        "recipient_name": verified_acct.get("accountName"),
        "amount": float(payload.amount),
        "novac_data": transfer_res,
    }


@router.get("/{driver_id}/stream")
async def stream_driver_alerts(driver_id: int, request: Request):
    queue = broadcaster.subscribe(driver_id)

    async def event_generator():
        try:
            # Initial handshake so browser confirms connection immediately
            yield "event: connected\ndata: {}\n\n"
            while True:
                if await request.is_disconnected():
                    break
                try:
                    # 20s heartbeat prevents Cloudflare/mobile proxies from killing idle connections
                    data = await asyncio.wait_for(queue.get(), timeout=20.0)
                    yield f"event: payment\ndata: {data}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            broadcaster.unsubscribe(driver_id, queue)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",  # Prevents Nginx/reverse proxies from buffering SSE
        },
    )