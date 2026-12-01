import json
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ..models import (
    ActivityEventType,
    AuctionActivityLog,
    AuctionStatus,
    Bid,
    ExtensionTriggerType,
    RFQ,
)
from ..schemas import (
    ActivityLogResponse,
    BidCreate,
    BidResponse,
    BidSubmissionResponse,
    RFQCreate,
    RFQDetailResponse,
    RFQSummaryResponse,
    SupplierRankingItem,
)
from ..time_utils import to_utc_iso, to_utc_naive, utc_now


@dataclass
class RankedSupplier:
    rank: int
    carrier_key: str
    carrier_name: str
    best_bid: Bid
    bid_count: int
    last_bid_at: datetime


def compute_auction_status(rfq: RFQ, now: datetime) -> AuctionStatus:
    """Evaluate real-time auction status from timestamps and force-close flags."""
    if rfq.is_force_closed:
        return AuctionStatus.FORCE_CLOSED

    effective_close = min(rfq.current_bid_close_time, rfq.forced_bid_close_time)

    if now < rfq.bid_start_time:
        return AuctionStatus.SCHEDULED

    if now < effective_close:
        return AuctionStatus.ACTIVE

    if rfq.extension_count > 0 and effective_close >= rfq.forced_bid_close_time:
        return AuctionStatus.FORCE_CLOSED

    return AuctionStatus.CLOSED


def compute_supplier_rankings(bids: list[Bid]) -> list[RankedSupplier]:
    """
    Compute supplier leaderboard (L1, L2, L3, ...) using each supplier's lowest bid.
    Ties are broken by earliest submission timestamp, then lowest bid ID.
    """
    by_supplier: dict[str, list[Bid]] = {}
    for bid in bids:
        key = bid.carrier_name.strip().lower()
        by_supplier.setdefault(key, []).append(bid)

    best_per_supplier: list[tuple[str, Bid, int, datetime]] = []
    for key, supplier_bids in by_supplier.items():
        best_bid = min(
            supplier_bids,
            key=lambda b: (b.total_price, b.submitted_at, b.id),
        )
        last_bid_at = max(b.submitted_at for b in supplier_bids)
        best_per_supplier.append((key, best_bid, len(supplier_bids), last_bid_at))

    best_per_supplier.sort(
        key=lambda item: (item[1].total_price, item[1].submitted_at, item[1].id)
    )

    rankings: list[RankedSupplier] = []
    for idx, (key, best_bid, count, last_bid_at) in enumerate(best_per_supplier, start=1):
        rankings.append(
            RankedSupplier(
                rank=idx,
                carrier_key=key,
                carrier_name=best_bid.carrier_name,
                best_bid=best_bid,
                bid_count=count,
                last_bid_at=last_bid_at,
            )
        )
    return rankings


def _format_rank_transition(
    prev_rankings: list[RankedSupplier],
    new_rankings: list[RankedSupplier],
) -> str:
    prev_map = {r.carrier_key: r.rank for r in prev_rankings}
    changes: list[str] = []
    for item in new_rankings:
        old_rank = prev_map.get(item.carrier_key)
        if old_rank is None:
            changes.append(f"{item.carrier_name} entered at L{item.rank}")
        elif old_rank != item.rank:
            changes.append(f"{item.carrier_name} L{old_rank} -> L{item.rank}")
    return ", ".join(changes) if changes else "Rankings reordered"


def _build_rfq_summary(rfq: RFQ, now: datetime) -> RFQSummaryResponse:
    auction_status = compute_auction_status(rfq, now)
    rankings = compute_supplier_rankings(rfq.bids)
    l1 = rankings[0] if rankings else None

    trigger_window_start = rfq.current_bid_close_time - timedelta(
        minutes=rfq.trigger_window_minutes
    )
    in_trigger_window = (
        auction_status == AuctionStatus.ACTIVE
        and rfq.is_british_auction
        and trigger_window_start <= now < rfq.current_bid_close_time
    )

    return RFQSummaryResponse(
        id=rfq.id,
        reference_id=rfq.reference_id,
        name=rfq.name,
        description=rfq.description,
        currency=rfq.currency,
        is_british_auction=rfq.is_british_auction,
        bid_start_time=to_utc_iso(rfq.bid_start_time),
        initial_bid_close_time=to_utc_iso(rfq.initial_bid_close_time),
        current_bid_close_time=to_utc_iso(rfq.current_bid_close_time),
        forced_bid_close_time=to_utc_iso(rfq.forced_bid_close_time),
        pickup_service_date=to_utc_iso(rfq.pickup_service_date),
        trigger_window_minutes=rfq.trigger_window_minutes,
        extension_duration_minutes=rfq.extension_duration_minutes,
        extension_trigger_type=ExtensionTriggerType(rfq.extension_trigger_type),
        status=auction_status,
        is_force_closed=rfq.is_force_closed,
        in_trigger_window=in_trigger_window,
        trigger_window_start=to_utc_iso(trigger_window_start),
        can_extend_further=rfq.current_bid_close_time < rfq.forced_bid_close_time,
        extension_count=rfq.extension_count,
        total_bids_count=len(rfq.bids),
        unique_suppliers_count=len(rankings),
        current_lowest_bid=l1.best_bid.total_price if l1 else None,
        current_l1_carrier=l1.carrier_name if l1 else None,
        server_time=to_utc_iso(now),
        created_at=to_utc_iso(rfq.created_at),
    )


def build_rfq_detail(rfq: RFQ, now: Optional[datetime] = None) -> RFQDetailResponse:
    now = now or utc_now()
    summary = _build_rfq_summary(rfq, now)
    rankings = compute_supplier_rankings(rfq.bids)
    rank_by_carrier = {r.carrier_key: r.rank for r in rankings}
    best_bid_ids = {r.best_bid.id for r in rankings}

    ranking_items = [
        SupplierRankingItem(
            rank=r.rank,
            rank_label=f"L{r.rank}",
            carrier_name=r.carrier_name,
            lowest_total_price=r.best_bid.total_price,
            freight_charges=r.best_bid.freight_charges,
            origin_charges=r.best_bid.origin_charges,
            destination_charges=r.best_bid.destination_charges,
            transit_time_days=r.best_bid.transit_time_days,
            quote_validity_date=to_utc_iso(r.best_bid.quote_validity_date),
            bid_count=r.bid_count,
            best_bid_id=r.best_bid.id,
            last_bid_at=to_utc_iso(r.last_bid_at),
        )
        for r in rankings
    ]

    sorted_bids = sorted(rfq.bids, key=lambda b: (b.total_price, b.submitted_at, b.id))
    bid_responses = []
    for bid in sorted_bids:
        c_key = bid.carrier_name.strip().lower()
        cur_rank = rank_by_carrier.get(c_key)
        bid_responses.append(
            BidResponse(
                id=bid.id,
                rfq_id=bid.rfq_id,
                carrier_name=bid.carrier_name,
                freight_charges=bid.freight_charges,
                origin_charges=bid.origin_charges,
                destination_charges=bid.destination_charges,
                total_price=bid.total_price,
                transit_time_days=bid.transit_time_days,
                quote_validity_date=to_utc_iso(bid.quote_validity_date),
                notes=bid.notes,
                rank_at_submission=bid.rank_at_submission,
                current_supplier_rank=cur_rank,
                current_supplier_rank_label=f"L{cur_rank}" if cur_rank else None,
                is_supplier_best_bid=bid.id in best_bid_ids,
                triggered_extension=bid.triggered_extension,
                submitted_at=to_utc_iso(bid.submitted_at),
            )
        )

    sorted_logs = sorted(
        rfq.activity_logs,
        key=lambda l: (l.created_at, l.id),
        reverse=True,
    )
    log_responses = []
    for log in sorted_logs:
        parsed_meta = None
        if log.metadata_json:
            try:
                parsed_meta = json.loads(log.metadata_json)
            except json.JSONDecodeError:
                parsed_meta = None
        log_responses.append(
            ActivityLogResponse(
                id=log.id,
                rfq_id=log.rfq_id,
                bid_id=log.bid_id,
                event_type=log.event_type,
                actor=log.actor,
                message=log.message,
                reason=log.reason,
                previous_close_time=to_utc_iso(log.previous_close_time),
                new_close_time=to_utc_iso(log.new_close_time),
                extension_minutes_added=log.extension_minutes_added,
                metadata=parsed_meta,
                created_at=to_utc_iso(log.created_at),
            )
        )

    return RFQDetailResponse(
        **summary.model_dump(),
        supplier_rankings=ranking_items,
        all_bids=bid_responses,
        activity_logs=log_responses,
    )


def list_rfqs(
    db: Session,
    status_filter: Optional[str] = None,
    search: Optional[str] = None,
    now: Optional[datetime] = None,
) -> list[RFQSummaryResponse]:
    now = now or utc_now()
    rfqs = db.query(RFQ).order_by(RFQ.created_at.desc(), RFQ.id.desc()).all()
    summaries = [_build_rfq_summary(rfq, now) for rfq in rfqs]

    if status_filter and status_filter.lower() != "all":
        target = status_filter.strip().lower()
        summaries = [s for s in summaries if s.status.value.lower() == target]

    if search and search.strip():
        q = search.strip().lower()
        summaries = [
            s
            for s in summaries
            if q in s.name.lower()
            or q in s.reference_id.lower()
            or (s.current_l1_carrier and q in s.current_l1_carrier.lower())
        ]

    return summaries


def create_rfq(
    db: Session, payload: RFQCreate, now: Optional[datetime] = None
) -> RFQDetailResponse:
    now = now or utc_now()

    existing = (
        db.query(RFQ)
        .filter(RFQ.reference_id == payload.reference_id)
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"An RFQ with Reference ID '{payload.reference_id}' already exists.",
        )

    start = to_utc_naive(payload.bid_start_time)
    close = to_utc_naive(payload.bid_close_time)
    forced = to_utc_naive(payload.forced_bid_close_time)
    pickup = to_utc_naive(payload.pickup_service_date)

    rfq = RFQ(
        reference_id=payload.reference_id,
        name=payload.name,
        description=payload.description,
        currency=payload.currency,
        is_british_auction=payload.is_british_auction,
        bid_start_time=start,
        initial_bid_close_time=close,
        current_bid_close_time=close,
        forced_bid_close_time=forced,
        pickup_service_date=pickup,
        trigger_window_minutes=payload.trigger_window_minutes,
        extension_duration_minutes=payload.extension_duration_minutes,
        extension_trigger_type=payload.extension_trigger_type.value,
        created_at=now,
    )
    db.add(rfq)
    db.flush()

    mode_label = (
        f"British Auction (X={rfq.trigger_window_minutes}m, Y={rfq.extension_duration_minutes}m, "
        f"Trigger={rfq.extension_trigger_type})"
        if rfq.is_british_auction
        else "Standard RFQ"
    )
    log = AuctionActivityLog(
        rfq_id=rfq.id,
        event_type=ActivityEventType.RFQ_CREATED.value,
        actor="Buyer",
        message=f"RFQ '{rfq.name}' ({rfq.reference_id}) created with {mode_label}.",
        new_close_time=rfq.current_bid_close_time,
        metadata_json=json.dumps(
            {
                "trigger_window_minutes": rfq.trigger_window_minutes,
                "extension_duration_minutes": rfq.extension_duration_minutes,
                "extension_trigger_type": rfq.extension_trigger_type,
                "forced_bid_close_time": to_utc_iso(rfq.forced_bid_close_time),
            }
        ),
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(rfq)
    return build_rfq_detail(rfq, now)


def get_rfq_detail(
    db: Session, rfq_id: int, now: Optional[datetime] = None
) -> RFQDetailResponse:
    now = now or utc_now()
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RFQ with id {rfq_id} not found.",
        )
    return build_rfq_detail(rfq, now)


def force_close_rfq(
    db: Session, rfq_id: int, reason: Optional[str] = None, now: Optional[datetime] = None
) -> RFQDetailResponse:
    now = now or utc_now()
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RFQ with id {rfq_id} not found.",
        )

    current_status = compute_auction_status(rfq, now)
    if current_status in (AuctionStatus.CLOSED, AuctionStatus.FORCE_CLOSED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"RFQ is already {current_status.value}.",
        )

    prev_close = rfq.current_bid_close_time
    rfq.is_force_closed = True
    rfq.force_closed_at = now

    close_reason = reason.strip() if reason and reason.strip() else "Manually force closed by buyer."
    log = AuctionActivityLog(
        rfq_id=rfq.id,
        event_type=ActivityEventType.FORCE_CLOSED.value,
        actor="Buyer",
        message=f"Auction force closed at {to_utc_iso(now)}.",
        reason=close_reason,
        previous_close_time=prev_close,
        new_close_time=now,
        created_at=now,
    )
    db.add(log)
    db.commit()
    db.refresh(rfq)
    return build_rfq_detail(rfq, now)


def submit_bid(
    db: Session,
    rfq_id: int,
    payload: BidCreate,
    now: Optional[datetime] = None,
) -> BidSubmissionResponse:
    now = now or utc_now()
    rfq = db.query(RFQ).filter(RFQ.id == rfq_id).first()
    if not rfq:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"RFQ with id {rfq_id} not found.",
        )

    current_status = compute_auction_status(rfq, now)
    if current_status == AuctionStatus.SCHEDULED:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Auction has not started yet. Bidding opens at {to_utc_iso(rfq.bid_start_time)}.",
        )
    if current_status in (AuctionStatus.CLOSED, AuctionStatus.FORCE_CLOSED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Auction is {current_status.value}. No further bids can be accepted.",
        )

    validity_dt = to_utc_naive(payload.quote_validity_date)
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    if validity_dt < today_start:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Quote validity date cannot be in the past.",
        )

    total_price = round(
        payload.freight_charges + payload.origin_charges + payload.destination_charges, 2
    )
    carrier_key = payload.carrier_name.strip().lower()

    # Evaluate rankings BEFORE this bid
    prev_rankings = compute_supplier_rankings(rfq.bids)
    prev_rank_map = {r.carrier_key: r for r in prev_rankings}

    if carrier_key in prev_rank_map:
        prev_best = prev_rank_map[carrier_key].best_bid.total_price
        if total_price >= prev_best:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"{payload.carrier_name} already has a bid of {rfq.currency} {prev_best:,.2f}. "
                    f"New bid ({rfq.currency} {total_price:,.2f}) must be strictly lower."
                ),
            )

    prev_close_time = rfq.current_bid_close_time
    bid = Bid(
        rfq_id=rfq.id,
        carrier_name=payload.carrier_name,
        freight_charges=round(payload.freight_charges, 2),
        origin_charges=round(payload.origin_charges, 2),
        destination_charges=round(payload.destination_charges, 2),
        total_price=total_price,
        transit_time_days=payload.transit_time_days,
        quote_validity_date=validity_dt,
        notes=payload.notes,
        submitted_at=now,
    )
    db.add(bid)
    db.flush()

    # Refresh relationship and evaluate rankings AFTER this bid
    db.refresh(rfq)
    new_rankings = compute_supplier_rankings(rfq.bids)
    new_rank_map = {r.carrier_key: r for r in new_rankings}

    new_supplier_rank = new_rank_map[carrier_key].rank
    prev_supplier_rank = prev_rank_map[carrier_key].rank if carrier_key in prev_rank_map else None
    bid.rank_at_submission = new_supplier_rank

    rank_desc = (
        f"L{prev_supplier_rank} -> L{new_supplier_rank}"
        if prev_supplier_rank is not None
        else f"entered at L{new_supplier_rank}"
    )

    bid_log = AuctionActivityLog(
        rfq_id=rfq.id,
        bid_id=bid.id,
        event_type=ActivityEventType.BID_SUBMITTED.value,
        actor=payload.carrier_name,
        message=(
            f"{payload.carrier_name} submitted a quote of {rfq.currency} {total_price:,.2f} "
            f"({rank_desc})."
        ),
        metadata_json=json.dumps(
            {
                "total_price": total_price,
                "freight_charges": bid.freight_charges,
                "origin_charges": bid.origin_charges,
                "destination_charges": bid.destination_charges,
                "transit_time_days": bid.transit_time_days,
                "previous_rank": prev_supplier_rank,
                "new_rank": new_supplier_rank,
            }
        ),
        created_at=now,
    )
    db.add(bid_log)

    # Evaluate British Auction extension rules
    extension_triggered = False
    extension_reason: Optional[str] = None
    capped_at_forced_close = False

    trigger_window_start = rfq.current_bid_close_time - timedelta(
        minutes=rfq.trigger_window_minutes
    )
    in_trigger_window = (
        rfq.is_british_auction
        and trigger_window_start <= now < rfq.current_bid_close_time
    )

    if in_trigger_window:
        prev_order = [r.carrier_key for r in prev_rankings]
        new_order = [r.carrier_key for r in new_rankings]
        prev_l1 = prev_rankings[0] if prev_rankings else None
        new_l1 = new_rankings[0] if new_rankings else None

        any_rank_changed = new_order != prev_order
        l1_changed = (prev_l1.carrier_key if prev_l1 else None) != (
            new_l1.carrier_key if new_l1 else None
        )

        trigger_type = ExtensionTriggerType(rfq.extension_trigger_type)
        should_extend = False
        candidate_reason = ""
        skip_reason = ""

        if trigger_type == ExtensionTriggerType.BID_RECEIVED:
            should_extend = True
            candidate_reason = (
                f"Bid received from {payload.carrier_name} within the "
                f"{rfq.trigger_window_minutes}-minute trigger window."
            )
        elif trigger_type == ExtensionTriggerType.ANY_RANK_CHANGE:
            if any_rank_changed:
                should_extend = True
                transition_text = _format_rank_transition(prev_rankings, new_rankings)
                candidate_reason = (
                    f"Supplier ranking changed ({transition_text}) within the "
                    f"{rfq.trigger_window_minutes}-minute trigger window."
                )
            else:
                skip_reason = (
                    f"Bid received inside the {rfq.trigger_window_minutes}-minute trigger window, "
                    f"but supplier rankings remained unchanged (rule: Any Supplier Rank Change)."
                )
        elif trigger_type == ExtensionTriggerType.L1_RANK_CHANGE:
            if l1_changed:
                should_extend = True
                prev_l1_name = prev_l1.carrier_name if prev_l1 else "None"
                new_l1_name = new_l1.carrier_name if new_l1 else "None"
                candidate_reason = (
                    f"Lowest bidder (L1) changed from {prev_l1_name} to {new_l1_name} "
                    f"within the {rfq.trigger_window_minutes}-minute trigger window."
                )
            else:
                current_l1_name = new_l1.carrier_name if new_l1 else payload.carrier_name
                skip_reason = (
                    f"Bid received inside the {rfq.trigger_window_minutes}-minute trigger window, "
                    f"but L1 bidder ({current_l1_name}) did not change (rule: L1 Rank Change)."
                )

        if should_extend:
            if rfq.current_bid_close_time >= rfq.forced_bid_close_time:
                db.add(
                    AuctionActivityLog(
                        rfq_id=rfq.id,
                        bid_id=bid.id,
                        event_type=ActivityEventType.EXTENSION_SKIPPED.value,
                        actor="System",
                        message="Extension blocked: auction has reached Forced Bid Close Time.",
                        reason=(
                            f"{candidate_reason} However, Current Bid Close Time is already at "
                            f"Forced Bid Close Time ({to_utc_iso(rfq.forced_bid_close_time)})."
                        ),
                        previous_close_time=prev_close_time,
                        new_close_time=rfq.current_bid_close_time,
                        created_at=now,
                    )
                )
            else:
                proposed_close = prev_close_time + timedelta(
                    minutes=rfq.extension_duration_minutes
                )
                if proposed_close > rfq.forced_bid_close_time:
                    new_close = rfq.forced_bid_close_time
                    capped_at_forced_close = True
                    candidate_reason += " Extension capped at Forced Bid Close Time."
                else:
                    new_close = proposed_close

                added_minutes = round((new_close - prev_close_time).total_seconds() / 60.0, 2)
                rfq.current_bid_close_time = new_close
                rfq.extension_count += 1
                bid.triggered_extension = True
                extension_triggered = True
                extension_reason = candidate_reason

                db.add(
                    AuctionActivityLog(
                        rfq_id=rfq.id,
                        bid_id=bid.id,
                        event_type=ActivityEventType.AUCTION_EXTENDED.value,
                        actor="System",
                        message=(
                            f"Auction extended by {added_minutes} min "
                            f"(new close: {to_utc_iso(new_close)})."
                        ),
                        reason=candidate_reason,
                        previous_close_time=prev_close_time,
                        new_close_time=new_close,
                        extension_minutes_added=added_minutes,
                        metadata_json=json.dumps(
                            {
                                "trigger_type": trigger_type.value,
                                "capped_at_forced_close": capped_at_forced_close,
                                "extension_number": rfq.extension_count,
                            }
                        ),
                        created_at=now,
                    )
                )
        else:
            db.add(
                AuctionActivityLog(
                    rfq_id=rfq.id,
                    bid_id=bid.id,
                    event_type=ActivityEventType.EXTENSION_SKIPPED.value,
                    actor="System",
                    message="Bid inside trigger window did not trigger an extension.",
                    reason=skip_reason,
                    previous_close_time=prev_close_time,
                    new_close_time=prev_close_time,
                    created_at=now,
                )
            )

    db.commit()
    db.refresh(rfq)
    db.refresh(bid)

    detail = build_rfq_detail(rfq, now)
    submitted_bid_resp = next(b for b in detail.all_bids if b.id == bid.id)

    return BidSubmissionResponse(
        bid=submitted_bid_resp,
        extension_triggered=extension_triggered,
        extension_reason=extension_reason,
        previous_close_time=to_utc_iso(prev_close_time),
        new_close_time=to_utc_iso(rfq.current_bid_close_time),
        capped_at_forced_close=capped_at_forced_close,
        rfq=detail,
    )
