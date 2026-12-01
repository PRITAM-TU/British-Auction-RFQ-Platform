from typing import Optional
from fastapi import APIRouter, Depends, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..database import get_db
from ..schemas import (
    BidCreate,
    BidSubmissionResponse,
    RFQCreate,
    RFQDetailResponse,
    RFQSummaryResponse,
)
from ..services import auction_engine

router = APIRouter(prefix="/api/rfqs", tags=["RFQs & British Auctions"])


class ForceCloseRequest(BaseModel):
    reason: Optional[str] = Field(default=None, max_length=500)


@router.get("", response_model=list[RFQSummaryResponse])
def list_rfqs(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    search: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
):
    """List all RFQs with current lowest bid, close times, and real-time status."""
    return auction_engine.list_rfqs(db, status_filter=status_filter, search=search)


@router.post("", response_model=RFQDetailResponse, status_code=status.HTTP_201_CREATED)
def create_rfq(payload: RFQCreate, db: Session = Depends(get_db)):
    """Create a new RFQ with British Auction configuration and validation rules."""
    return auction_engine.create_rfq(db, payload)


@router.get("/{rfq_id}", response_model=RFQDetailResponse)
def get_rfq(rfq_id: int, db: Session = Depends(get_db)):
    """Get full RFQ details, supplier rankings (L1, L2, ...), all bids, and activity log."""
    return auction_engine.get_rfq_detail(db, rfq_id)


@router.post(
    "/{rfq_id}/bids",
    response_model=BidSubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
def submit_bid(rfq_id: int, payload: BidCreate, db: Session = Depends(get_db)):
    """Submit a supplier quote/bid and evaluate British Auction auto-extension rules."""
    return auction_engine.submit_bid(db, rfq_id, payload)


@router.post("/{rfq_id}/force-close", response_model=RFQDetailResponse)
def force_close_rfq(
    rfq_id: int,
    payload: Optional[ForceCloseRequest] = None,
    db: Session = Depends(get_db),
):
    """Manually force-close an active or scheduled RFQ auction."""
    reason = payload.reason if payload else None
    return auction_engine.force_close_rfq(db, rfq_id, reason=reason)
