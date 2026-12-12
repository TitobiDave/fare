from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from database import get_db
from models import Driver
from schemas import FareSettingsRequest, FareSettingsResponse
from security import get_session_driver_id

router = APIRouter(prefix="/api/driver", tags=["driver"])


def get_authenticated_driver(request: Request, db: Session) -> Driver:
    driver = db.get(Driver, get_session_driver_id(request))
    if not driver:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    return driver


@router.get("/settings", response_model=FareSettingsResponse)
def get_settings(
    request: Request,
    db: Session = Depends(get_db),
) -> FareSettingsResponse:
    driver = get_authenticated_driver(request, db)
    return FareSettingsResponse(route_name=driver.route_name, fare_amount=driver.fare_amount)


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
    return FareSettingsResponse(route_name=driver.route_name, fare_amount=driver.fare_amount)