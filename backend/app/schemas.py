from datetime import datetime
from typing import Optional
from pydantic import BaseModel, Field, field_validator, model_validator

from .models import ActivityEventType, AuctionStatus, ExtensionTriggerType
from .time_utils import to_utc_iso, to_utc_naive


class RFQCreate(BaseModel):
    reference_id: str = Field(..., min_length=2, max_length=64, examples=["RFQ-2026-101"])
    name: str = Field(..., min_length=2, max_length=200, examples=["Shanghai to Rotterdam Ocean FCL"])
    description: Optional[str] = Field(default=None, max_length=2000)
    currency: str = Field(default="USD", min_length=3, max_length=10)

    is_british_auction: bool = Field(default=True)
    bid_start_time: datetime
    bid_close_time: datetime
    forced_bid_close_time: datetime
    pickup_service_date: datetime

    trigger_window_minutes: int = Field(default=10, ge=1, le=1440)
    extension_duration_minutes: int = Field(default=5, ge=1, le=1440)
    extension_trigger_type: ExtensionTriggerType = Field(
        default=ExtensionTriggerType.BID_RECEIVED
    )

    @field_validator("reference_id", "name", "currency")
    @classmethod
    def strip_text(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Field cannot be empty or whitespace")
        return cleaned

    @field_validator("currency")
    @classmethod
    def upper_currency(cls, v: str) -> str:
        return v.upper()

    @model_validator(mode="after")
    def validate_dates(self):
        start = to_utc_naive(self.bid_start_time)
        close = to_utc_naive(self.bid_close_time)
        forced = to_utc_naive(self.forced_bid_close_time)

        if close <= start:
            raise ValueError("Bid Close Date & Time must be strictly greater than Bid Start Date & Time.")
        if forced <= close:
            raise ValueError("Forced Bid Close Date & Time must be strictly greater than Bid Close Date & Time.")
        return self


class BidCreate(BaseModel):
    carrier_name: str = Field(..., min_length=2, max_length=150, examples=["Maersk Line"])
    freight_charges: float = Field(..., ge=0)
    origin_charges: float = Field(..., ge=0)
    destination_charges: float = Field(..., ge=0)
    transit_time_days: int = Field(..., ge=1, le=365)
    quote_validity_date: datetime
    notes: Optional[str] = Field(default=None, max_length=1000)

    @field_validator("carrier_name")
    @classmethod
    def strip_carrier(cls, v: str) -> str:
        cleaned = v.strip()
        if not cleaned:
            raise ValueError("Carrier Name cannot be empty")
        return cleaned

    @model_validator(mode="after")
    def validate_total(self):
        total = round(self.freight_charges + self.origin_charges + self.destination_charges, 2)
        if total <= 0:
            raise ValueError("Total quote price (Freight + Origin + Destination) must be greater than 0.")
        return self


class BidResponse(BaseModel):
    id: int
    rfq_id: int
    carrier_name: str
    freight_charges: float
    origin_charges: float
    destination_charges: float
    total_price: float
    transit_time_days: int
    quote_validity_date: str
    notes: Optional[str] = None
    rank_at_submission: Optional[int] = None
    current_supplier_rank: Optional[int] = None
    current_supplier_rank_label: Optional[str] = None
    is_supplier_best_bid: bool = False
    triggered_extension: bool = False
    submitted_at: str


class SupplierRankingItem(BaseModel):
    rank: int
    rank_label: str
    carrier_name: str
    lowest_total_price: float
    freight_charges: float
    origin_charges: float
    destination_charges: float
    transit_time_days: int
    quote_validity_date: str
    bid_count: int
    best_bid_id: int
    last_bid_at: str


class ActivityLogResponse(BaseModel):
    id: int
    rfq_id: int
    bid_id: Optional[int] = None
    event_type: str
    actor: Optional[str] = None
    message: str
    reason: Optional[str] = None
    previous_close_time: Optional[str] = None
    new_close_time: Optional[str] = None
    extension_minutes_added: Optional[float] = None
    metadata: Optional[dict] = None
    created_at: str


class RFQSummaryResponse(BaseModel):
    id: int
    reference_id: str
    name: str
    description: Optional[str] = None
    currency: str
    is_british_auction: bool
    bid_start_time: str
    initial_bid_close_time: str
    current_bid_close_time: str
    forced_bid_close_time: str
    pickup_service_date: str
    trigger_window_minutes: int
    extension_duration_minutes: int
    extension_trigger_type: ExtensionTriggerType
    status: AuctionStatus
    is_force_closed: bool
    in_trigger_window: bool
    trigger_window_start: str
    can_extend_further: bool
    extension_count: int
    total_bids_count: int
    unique_suppliers_count: int
    current_lowest_bid: Optional[float] = None
    current_l1_carrier: Optional[str] = None
    server_time: str
    created_at: str


class RFQDetailResponse(RFQSummaryResponse):
    supplier_rankings: list[SupplierRankingItem]
    all_bids: list[BidResponse]
    activity_logs: list[ActivityLogResponse]


class BidSubmissionResponse(BaseModel):
    bid: BidResponse
    extension_triggered: bool
    extension_reason: Optional[str] = None
    previous_close_time: str
    new_close_time: str
    capped_at_forced_close: bool = False
    rfq: RFQDetailResponse


class ServerTimeHelper:
    @staticmethod
    def iso(dt: Optional[datetime]) -> Optional[str]:
        return to_utc_iso(dt)
