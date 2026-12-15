from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models import Transaction

router = APIRouter(prefix="/api/transactions", tags=["transactions"])


@router.get("/")
def list_transactions(
    trip_id: int | None = Query(default=None),
    limit: int = Query(default=50, le=100),
    db: Session = Depends(get_db),
):
    query = db.query(Transaction).order_by(Transaction.created_at.desc())
    if trip_id is not None:
        query = query.filter(Transaction.trip_id == trip_id)
    return query.limit(limit).all()


@router.get("/{transaction_ref}")
def get_transaction_by_ref(
    transaction_ref: str,
    db: Session = Depends(get_db),
):
    tx = (
        db.query(Transaction)
        .filter(Transaction.transaction_ref == transaction_ref)
        .first()
    )
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    return tx