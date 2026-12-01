from datetime import timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

from app.database import Base, create_in_memory_engine, get_db
from app.main import app
from app.models import ActivityEventType, AuctionStatus, ExtensionTriggerType
from app.schemas import BidCreate, RFQCreate
from app.services import auction_engine
from app.time_utils import utc_now


@pytest.fixture()
def db_session():
    test_engine = create_in_memory_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()


@pytest.fixture()
def client():
    test_engine = create_in_memory_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
    test_engine.dispose()


def _make_rfq(
    db,
    now,
    ref_id="RFQ-TEST-1",
    trigger_type=ExtensionTriggerType.BID_RECEIVED,
    start_offset_min=-30,
    close_offset_min=10,
    forced_offset_min=20,
    trigger_window=10,
    extension_duration=5,
):
    return auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id=ref_id,
            name="Test Lane FCL",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now + timedelta(minutes=start_offset_min),
            bid_close_time=now + timedelta(minutes=close_offset_min),
            forced_bid_close_time=now + timedelta(minutes=forced_offset_min),
            pickup_service_date=now + timedelta(days=7),
            trigger_window_minutes=trigger_window,
            extension_duration_minutes=extension_duration,
            extension_trigger_type=trigger_type,
        ),
        now=now,
    )


def _bid(carrier: str, freight: float, now):
    return BidCreate(
        carrier_name=carrier,
        freight_charges=freight,
        origin_charges=100.0,
        destination_charges=100.0,
        transit_time_days=14,
        quote_validity_date=now + timedelta(days=30),
    )


def test_validation_forced_close_must_exceed_bid_close(client):
    now = utc_now()
    resp = client.post(
        "/api/rfqs",
        json={
            "reference_id": "RFQ-BAD-1",
            "name": "Invalid Close Times",
            "bid_start_time": (now - timedelta(minutes=10)).isoformat(),
            "bid_close_time": (now + timedelta(minutes=20)).isoformat(),
            "forced_bid_close_time": (now + timedelta(minutes=20)).isoformat(),
            "pickup_service_date": (now + timedelta(days=5)).isoformat(),
            "trigger_window_minutes": 10,
            "extension_duration_minutes": 5,
            "extension_trigger_type": "BID_RECEIVED",
        },
    )
    assert resp.status_code == 422


def test_bid_outside_trigger_window_does_not_extend(db_session):
    now = utc_now()
    rfq = _make_rfq(
        db_session,
        now,
        close_offset_min=30,
        forced_offset_min=60,
        trigger_window=10,
        extension_duration=5,
    )
    res = auction_engine.submit_bid(db_session, rfq.id, _bid("Maersk", 1000, now), now=now)
    assert res.extension_triggered is False
    assert res.new_close_time == res.previous_close_time
    assert res.rfq.extension_count == 0


def test_bid_received_inside_trigger_window_extends_and_caps_at_forced_close(db_session):
    now = utc_now()
    # Close at +8m, Forced close at +11m, trigger window 10m, extension 5m
    rfq = _make_rfq(
        db_session,
        now,
        trigger_type=ExtensionTriggerType.BID_RECEIVED,
        close_offset_min=8,
        forced_offset_min=11,
        trigger_window=10,
        extension_duration=5,
    )
    # 1st bid at T+0 (inside 10m window): +5m would be +13m, capped at +11m!
    res = auction_engine.submit_bid(db_session, rfq.id, _bid("Maersk", 1000, now), now=now)
    assert res.extension_triggered is True
    assert res.capped_at_forced_close is True
    assert res.new_close_time == rfq.forced_bid_close_time
    assert res.rfq.extension_count == 1
    assert "capped at Forced Bid Close Time" in res.extension_reason

    # 2nd bid at T+1m: already at forced close, must NOT exceed forced close
    res2 = auction_engine.submit_bid(
        db_session, rfq.id, _bid("MSC", 950, now), now=now + timedelta(minutes=1)
    )
    assert res2.extension_triggered is False
    assert res2.new_close_time == rfq.forced_bid_close_time
    assert res2.rfq.extension_count == 1

    # At T+12m (past forced close): status must be Force Closed and bids rejected
    detail_after = auction_engine.get_rfq_detail(
        db_session, rfq.id, now=now + timedelta(minutes=12)
    )
    assert detail_after.status == AuctionStatus.FORCE_CLOSED


def test_any_rank_change_trigger_behavior(db_session):
    now = utc_now()
    rfq = _make_rfq(
        db_session,
        now,
        trigger_type=ExtensionTriggerType.ANY_RANK_CHANGE,
        close_offset_min=20,
        forced_offset_min=50,
        trigger_window=10,
        extension_duration=5,
    )
    # Place initial bids outside trigger window (at T+0, close is T+20)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier A", 1000, now), now=now)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier B", 1200, now), now=now)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier C", 1400, now), now=now)

    # Inside trigger window at T+12m (close is T+20m, window starts T+10m):
    # Carrier C lowers to 1300 -> still L3, rankings unchanged -> NO extension
    res_no_change = auction_engine.submit_bid(
        db_session, rfq.id, _bid("Carrier C", 1300, now), now=now + timedelta(minutes=12)
    )
    assert res_no_change.extension_triggered is False
    assert any(
        log.event_type == ActivityEventType.EXTENSION_SKIPPED.value
        for log in res_no_change.rfq.activity_logs
    )

    # Carrier C lowers to 1100 -> swaps L3 -> L2 (L1 is still Carrier A) -> SHOULD extend!
    res_l2_change = auction_engine.submit_bid(
        db_session, rfq.id, _bid("Carrier C", 1100, now), now=now + timedelta(minutes=13)
    )
    assert res_l2_change.extension_triggered is True
    assert res_l2_change.rfq.extension_count == 1
    assert "Carrier C L3 -> L2" in res_l2_change.extension_reason


def test_l1_rank_change_trigger_behavior(db_session):
    now = utc_now()
    rfq = _make_rfq(
        db_session,
        now,
        trigger_type=ExtensionTriggerType.L1_RANK_CHANGE,
        close_offset_min=20,
        forced_offset_min=50,
        trigger_window=10,
        extension_duration=5,
    )
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier A", 1000, now), now=now)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier B", 1200, now), now=now)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Carrier C", 1400, now), now=now)

    # Inside trigger window: Carrier C lowers to 1100 (becomes L2, L1 still Carrier A) -> NO extension
    res_non_l1 = auction_engine.submit_bid(
        db_session, rfq.id, _bid("Carrier C", 1100, now), now=now + timedelta(minutes=12)
    )
    assert res_non_l1.extension_triggered is False

    # Carrier B lowers to 900 (becomes new L1!) -> SHOULD extend!
    res_new_l1 = auction_engine.submit_bid(
        db_session, rfq.id, _bid("Carrier B", 900, now), now=now + timedelta(minutes=13)
    )
    assert res_new_l1.extension_triggered is True
    assert res_new_l1.rfq.current_l1_carrier == "Carrier B"
    assert "Lowest bidder (L1) changed from Carrier A to Carrier B" in res_new_l1.extension_reason


def test_supplier_cannot_submit_higher_or_equal_bid(db_session):
    now = utc_now()
    rfq = _make_rfq(db_session, now)
    auction_engine.submit_bid(db_session, rfq.id, _bid("Maersk", 1000, now), now=now)

    with pytest.raises(Exception) as exc_info:
        auction_engine.submit_bid(db_session, rfq.id, _bid("Maersk", 1000, now), now=now)
    assert "strictly lower" in str(exc_info.value.detail)


def test_api_end_to_end_and_force_close(client):
    now = utc_now()
    create_resp = client.post(
        "/api/rfqs",
        json={
            "reference_id": "RFQ-API-001",
            "name": "API End-to-End Test RFQ",
            "currency": "USD",
            "is_british_auction": True,
            "bid_start_time": (now - timedelta(minutes=5)).isoformat(),
            "bid_close_time": (now + timedelta(minutes=6)).isoformat(),
            "forced_bid_close_time": (now + timedelta(minutes=30)).isoformat(),
            "pickup_service_date": (now + timedelta(days=5)).isoformat(),
            "trigger_window_minutes": 10,
            "extension_duration_minutes": 5,
            "extension_trigger_type": "BID_RECEIVED",
        },
    )
    assert create_resp.status_code == 201
    rfq_id = create_resp.json()["id"]

    bid_resp = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "carrier_name": "Maersk Line",
            "freight_charges": 2000,
            "origin_charges": 250,
            "destination_charges": 250,
            "transit_time_days": 22,
            "quote_validity_date": (now + timedelta(days=30)).isoformat(),
        },
    )
    assert bid_resp.status_code == 201
    data = bid_resp.json()
    assert data["extension_triggered"] is True
    assert data["rfq"]["extension_count"] == 1
    assert data["rfq"]["current_lowest_bid"] == 2500.0

    # List RFQs
    list_resp = client.get("/api/rfqs")
    assert list_resp.status_code == 200
    assert any(item["reference_id"] == "RFQ-API-001" for item in list_resp.json())

    # Force close
    fc_resp = client.post(f"/api/rfqs/{rfq_id}/force-close", json={"reason": "Awarded early"})
    assert fc_resp.status_code == 200
    assert fc_resp.json()["status"] == "Force Closed"

    # Submitting after force close fails
    closed_bid_resp = client.post(
        f"/api/rfqs/{rfq_id}/bids",
        json={
            "carrier_name": "MSC",
            "freight_charges": 1800,
            "origin_charges": 200,
            "destination_charges": 200,
            "transit_time_days": 20,
            "quote_validity_date": (now + timedelta(days=30)).isoformat(),
        },
    )
    assert closed_bid_resp.status_code == 400
