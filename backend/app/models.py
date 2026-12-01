from enum import Enum
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from .database import Base
from .time_utils import utc_now


class ExtensionTriggerType(str, Enum):
    BID_RECEIVED = "BID_RECEIVED"
    ANY_RANK_CHANGE = "ANY_RANK_CHANGE"
    L1_RANK_CHANGE = "L1_RANK_CHANGE"


class AuctionStatus(str, Enum):
    SCHEDULED = "Scheduled"
    ACTIVE = "Active"
    CLOSED = "Closed"
    FORCE_CLOSED = "Force Closed"


class ActivityEventType(str, Enum):
    RFQ_CREATED = "RFQ_CREATED"
    BID_SUBMITTED = "BID_SUBMITTED"
    AUCTION_EXTENDED = "AUCTION_EXTENDED"
    EXTENSION_SKIPPED = "EXTENSION_SKIPPED"
    FORCE_CLOSED = "FORCE_CLOSED"


class RFQ(Base):
    __tablename__ = "rfqs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    reference_id = Column(String(64), unique=True, nullable=False, index=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, nullable=True)
    currency = Column(String(10), nullable=False, default="USD")

    is_british_auction = Column(Boolean, nullable=False, default=True)
    bid_start_time = Column(DateTime, nullable=False)
    initial_bid_close_time = Column(DateTime, nullable=False)
    current_bid_close_time = Column(DateTime, nullable=False)
    forced_bid_close_time = Column(DateTime, nullable=False)
    pickup_service_date = Column(DateTime, nullable=False)

    trigger_window_minutes = Column(Integer, nullable=False, default=10)
    extension_duration_minutes = Column(Integer, nullable=False, default=5)
    extension_trigger_type = Column(
        String(32), nullable=False, default=ExtensionTriggerType.BID_RECEIVED.value
    )

    is_force_closed = Column(Boolean, nullable=False, default=False)
    force_closed_at = Column(DateTime, nullable=True)
    extension_count = Column(Integer, nullable=False, default=0)
    created_at = Column(DateTime, nullable=False, default=utc_now)

    bids = relationship(
        "Bid", back_populates="rfq", cascade="all, delete-orphan", order_by="Bid.total_price.asc()"
    )
    activity_logs = relationship(
        "AuctionActivityLog",
        back_populates="rfq",
        cascade="all, delete-orphan",
        order_by="AuctionActivityLog.created_at.desc(), AuctionActivityLog.id.desc()",
    )


class Bid(Base):
    __tablename__ = "bids"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    rfq_id = Column(Integer, ForeignKey("rfqs.id", ondelete="CASCADE"), nullable=False, index=True)
    carrier_name = Column(String(150), nullable=False, index=True)

    freight_charges = Column(Float, nullable=False)
    origin_charges = Column(Float, nullable=False)
    destination_charges = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False, index=True)

    transit_time_days = Column(Integer, nullable=False)
    quote_validity_date = Column(DateTime, nullable=False)
    notes = Column(Text, nullable=True)

    rank_at_submission = Column(Integer, nullable=True)
    triggered_extension = Column(Boolean, nullable=False, default=False)
    submitted_at = Column(DateTime, nullable=False, default=utc_now, index=True)

    rfq = relationship("RFQ", back_populates="bids")


class AuctionActivityLog(Base):
    __tablename__ = "auction_activity_logs"

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    rfq_id = Column(Integer, ForeignKey("rfqs.id", ondelete="CASCADE"), nullable=False, index=True)
    bid_id = Column(Integer, ForeignKey("bids.id", ondelete="SET NULL"), nullable=True)

    event_type = Column(String(32), nullable=False, index=True)
    actor = Column(String(150), nullable=True)
    message = Column(Text, nullable=False)
    reason = Column(Text, nullable=True)

    previous_close_time = Column(DateTime, nullable=True)
    new_close_time = Column(DateTime, nullable=True)
    extension_minutes_added = Column(Float, nullable=True)
    metadata_json = Column(Text, nullable=True)

    created_at = Column(DateTime, nullable=False, default=utc_now, index=True)

    rfq = relationship("RFQ", back_populates="activity_logs")
