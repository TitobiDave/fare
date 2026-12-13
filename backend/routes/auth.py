from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import Driver
from schemas import DriverResponse, LoginRequest, RegisterRequest
from security import (
    clear_session_cookie,
    ensure_auth_configured,
    get_session_driver_id,
    hash_password,
    set_session_cookie,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["authentication"])


@router.post("/register", response_model=DriverResponse, status_code=201)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Driver:
    ensure_auth_configured()
    existing = db.scalar(select(Driver).where(Driver.email == payload.email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists.")

    driver = Driver(
        full_name=payload.full_name,
        email=payload.email,
        password_hash=hash_password(payload.password),
    )
    db.add(driver)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="An account with this email already exists.")
    db.refresh(driver)
    set_session_cookie(response, request, driver.id)
    return driver


@router.post("/login", response_model=DriverResponse)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> Driver:
    ensure_auth_configured()
    driver = db.scalar(select(Driver).where(Driver.email == payload.email))
    if not driver or not verify_password(payload.password, driver.password_hash):
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    set_session_cookie(response, request, driver.id)
    return driver


@router.get("/me", response_model=DriverResponse)
def current_driver(request: Request, db: Session = Depends(get_db)) -> Driver:
    driver_id = get_session_driver_id(request)
    driver = db.get(Driver, driver_id)
    if not driver:
        raise HTTPException(status_code=401, detail="Your session has expired. Please sign in again.")
    return driver


@router.post("/logout", status_code=204)
def logout(response: Response) -> Response:
    clear_session_cookie(response)
    response.status_code = 204
    return response
