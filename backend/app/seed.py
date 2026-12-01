from datetime import timedelta
from sqlalchemy.orm import Session

from .models import ExtensionTriggerType, RFQ
from .schemas import BidCreate, RFQCreate
from .services import auction_engine
from .time_utils import utc_now


def seed_demo_data(db: Session) -> None:
    """Populate realistic British Auction RFQs in the in-memory SQLite database."""
    if db.query(RFQ).count() > 0:
        return

    now = utc_now()
    validity_30d = now + timedelta(days=30)
    validity_45d = now + timedelta(days=45)

    # 1. Active RFQ currently INSIDE its 10-minute trigger window (L1 Rank Change)
    rfq1 = auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id="RFQ-2026-101",
            name="Shanghai (CNSHA) → Rotterdam (NLRTM) 40'HC FCL",
            description="2x 40'HC containers of consumer electronics. Port-to-door terms with customs clearance.",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now - timedelta(minutes=45),
            bid_close_time=now + timedelta(minutes=7),
            forced_bid_close_time=now + timedelta(minutes=22),
            pickup_service_date=now + timedelta(days=10),
            trigger_window_minutes=10,
            extension_duration_minutes=5,
            extension_trigger_type=ExtensionTriggerType.L1_RANK_CHANGE,
        ),
        now=now - timedelta(minutes=45),
    )
    auction_engine.submit_bid(
        db,
        rfq1.id,
        BidCreate(
            carrier_name="Hapag-Lloyd",
            freight_charges=2780,
            origin_charges=340,
            destination_charges=400,
            transit_time_days=31,
            quote_validity_date=validity_30d,
            notes="Direct sailing via Suez.",
        ),
        now=now - timedelta(minutes=32),
    )
    auction_engine.submit_bid(
        db,
        rfq1.id,
        BidCreate(
            carrier_name="MSC Cargo",
            freight_charges=2600,
            origin_charges=310,
            destination_charges=390,
            transit_time_days=29,
            quote_validity_date=validity_30d,
            notes="Includes 14 days free detention at destination.",
        ),
        now=now - timedelta(minutes=24),
    )
    auction_engine.submit_bid(
        db,
        rfq1.id,
        BidCreate(
            carrier_name="Maersk Line",
            freight_charges=2450,
            origin_charges=320,
            destination_charges=380,
            transit_time_days=28,
            quote_validity_date=validity_45d,
            notes="Guaranteed space allocation on AE7 loop.",
        ),
        now=now - timedelta(minutes=16),
    )

    # 2. Active RFQ inside 15-minute trigger window (Any Rank Change)
    rfq2 = auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id="RFQ-2026-102",
            name="Los Angeles (USLAX) → Tokyo (JPTYO) Air Freight Express",
            description="4,200 kg temperature-monitored medical diagnostics equipment, palletized.",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now - timedelta(minutes=30),
            bid_close_time=now + timedelta(minutes=9),
            forced_bid_close_time=now + timedelta(minutes=25),
            pickup_service_date=now + timedelta(days=4),
            trigger_window_minutes=15,
            extension_duration_minutes=4,
            extension_trigger_type=ExtensionTriggerType.ANY_RANK_CHANGE,
        ),
        now=now - timedelta(minutes=30),
    )
    auction_engine.submit_bid(
        db,
        rfq2.id,
        BidCreate(
            carrier_name="Expeditors",
            freight_charges=4650,
            origin_charges=380,
            destination_charges=360,
            transit_time_days=4,
            quote_validity_date=validity_30d,
            notes="Main-deck freighter service.",
        ),
        now=now - timedelta(minutes=22),
    )
    auction_engine.submit_bid(
        db,
        rfq2.id,
        BidCreate(
            carrier_name="Kuehne+Nagel",
            freight_charges=4380,
            origin_charges=340,
            destination_charges=330,
            transit_time_days=3,
            quote_validity_date=validity_30d,
            notes="Active thermal blanket protection included.",
        ),
        now=now - timedelta(minutes=18),
    )
    auction_engine.submit_bid(
        db,
        rfq2.id,
        BidCreate(
            carrier_name="DHL Global Forwarding",
            freight_charges=4180,
            origin_charges=320,
            destination_charges=320,
            transit_time_days=3,
            quote_validity_date=validity_45d,
            notes="Priority uplift guaranteed.",
        ),
        now=now - timedelta(minutes=14),
    )

    # 3. Active RFQ not yet in trigger window (Bid Received trigger)
    rfq3 = auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id="RFQ-2026-103",
            name="Mumbai (INBOM) → Hamburg (DEHAM) 20' Reefer",
            description="Pharmaceutical ingredients maintained at +2°C to +8°C.",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now - timedelta(minutes=20),
            bid_close_time=now + timedelta(minutes=45),
            forced_bid_close_time=now + timedelta(minutes=90),
            pickup_service_date=now + timedelta(days=12),
            trigger_window_minutes=10,
            extension_duration_minutes=5,
            extension_trigger_type=ExtensionTriggerType.BID_RECEIVED,
        ),
        now=now - timedelta(minutes=20),
    )
    auction_engine.submit_bid(
        db,
        rfq3.id,
        BidCreate(
            carrier_name="ONE Line",
            freight_charges=3540,
            origin_charges=360,
            destination_charges=390,
            transit_time_days=25,
            quote_validity_date=validity_30d,
        ),
        now=now - timedelta(minutes=12),
    )
    auction_engine.submit_bid(
        db,
        rfq3.id,
        BidCreate(
            carrier_name="CMA CGM",
            freight_charges=3390,
            origin_charges=340,
            destination_charges=370,
            transit_time_days=24,
            quote_validity_date=validity_30d,
        ),
        now=now - timedelta(minutes=8),
    )

    # 4. Force Closed RFQ (extended twice and capped at forced_bid_close_time)
    rfq4 = auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id="RFQ-2026-098",
            name="Shenzhen (CNSZX) → Felixstowe (GBFXT) LCL Consolidation",
            description="18 CBM retail apparel shipment, CFS-to-door.",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now - timedelta(minutes=90),
            bid_close_time=now - timedelta(minutes=18),
            forced_bid_close_time=now - timedelta(minutes=10),
            pickup_service_date=now + timedelta(days=7),
            trigger_window_minutes=10,
            extension_duration_minutes=5,
            extension_trigger_type=ExtensionTriggerType.BID_RECEIVED,
        ),
        now=now - timedelta(minutes=90),
    )
    auction_engine.submit_bid(
        db,
        rfq4.id,
        BidCreate(
            carrier_name="DSV Air & Sea",
            freight_charges=1450,
            origin_charges=260,
            destination_charges=290,
            transit_time_days=30,
            quote_validity_date=validity_30d,
        ),
        now=now - timedelta(minutes=40),
    )
    # Bid inside trigger window -> extends close from -18m to -13m
    auction_engine.submit_bid(
        db,
        rfq4.id,
        BidCreate(
            carrier_name="DB Schenker",
            freight_charges=1320,
            origin_charges=250,
            destination_charges=280,
            transit_time_days=28,
            quote_validity_date=validity_30d,
        ),
        now=now - timedelta(minutes=21),
    )
    # Second bid inside extended trigger window -> +5m proposed (-8m), capped at Forced Close (-10m)
    auction_engine.submit_bid(
        db,
        rfq4.id,
        BidCreate(
            carrier_name="DSV Air & Sea",
            freight_charges=1240,
            origin_charges=240,
            destination_charges=270,
            transit_time_days=29,
            quote_validity_date=validity_30d,
        ),
        now=now - timedelta(minutes=15),
    )

    # 5. Closed Naturally RFQ (closed without reaching forced close)
    rfq5 = auction_engine.create_rfq(
        db,
        RFQCreate(
            reference_id="RFQ-2026-097",
            name="Singapore (SGSIN) → Sydney (AUSYD) Breakbulk Charter",
            description="Industrial CNC machinery crate (12.5 MT, out-of-gauge).",
            currency="USD",
            is_british_auction=True,
            bid_start_time=now - timedelta(minutes=180),
            bid_close_time=now - timedelta(minutes=35),
            forced_bid_close_time=now - timedelta(minutes=5),
            pickup_service_date=now + timedelta(days=15),
            trigger_window_minutes=10,
            extension_duration_minutes=5,
            extension_trigger_type=ExtensionTriggerType.L1_RANK_CHANGE,
        ),
        now=now - timedelta(minutes=180),
    )
    auction_engine.submit_bid(
        db,
        rfq5.id,
        BidCreate(
            carrier_name="COSCO Shipping",
            freight_charges=6200,
            origin_charges=750,
            destination_charges=850,
            transit_time_days=16,
            quote_validity_date=validity_45d,
        ),
        now=now - timedelta(minutes=100),
    )
    auction_engine.submit_bid(
        db,
        rfq5.id,
        BidCreate(
            carrier_name="Maersk Line",
            freight_charges=5950,
            origin_charges=720,
            destination_charges=810,
            transit_time_days=14,
            quote_validity_date=validity_45d,
        ),
        now=now - timedelta(minutes=80),
    )
