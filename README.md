# British Auction in RFQ System

A full-stack **Request for Quotation (RFQ)** and **British Auction** reverse-bidding platform built with **FastAPI**, **In-Memory SQLite** (SQLAlchemy ORM), and **React** (Vite).

Suppliers compete openly by lowering their quotes across itemized logistics charges (Freight, Origin, Destination). When qualifying bidding activity occurs inside a configurable **Trigger Window ($X$ minutes)** before the auction closes, the system automatically extends the close time by **Extension Duration ($Y$ minutes)**—while strictly guaranteeing the auction never extends past the **Forced Bid Close Time**.

---

## Table of Contents

1. [High-Level Design (HLD) & Architecture](#1-high-level-design-hld--architecture)
2. [Database Schema Design (In-Memory SQLite)](#2-database-schema-design-in-memory-sqlite)
3. [British Auction Rules & Extension Engine](#3-british-auction-rules--extension-engine)
4. [REST API Reference](#4-rest-api-reference)
5. [Frontend Features & Design](#5-frontend-features--design)
6. [Project Structure](#6-project-structure)
7. [Setup & Running Locally](#7-setup--running-locally)
8. [Running Tests](#8-running-tests)

---

## 1. High-Level Design (HLD) & Architecture

### System Architecture Diagram

```mermaid
flowchart LR
    User["Buyer / Supplier Browser\n(React + Vite UI)"]

    subgraph Frontend["Frontend Layer (React 18)"]
        ListPage["Auction Listing Page\n(Status, L1 Bid, Countdowns)"]
        CreateModal["Create RFQ Modal\n(Validation & Rules Config)"]
        DetailPage["Auction Details Page\n(Rankings, Bids, Activity Log)"]
        ApiClient["Fetch API Client\n(/api/rfqs/* + 3s Polling)"]
    end

    subgraph Backend["Backend Layer (FastAPI)"]
        Router["RFQs REST Router\n(/api/rfqs)"]
        Schemas["Pydantic v2 Schemas\n(Date & Charge Validation)"]
        Engine["British Auction Engine\n(Ranking + Trigger + Extension)"]
        Seeder["Startup Lifespan Seeder\n(Demo RFQs & Bids)"]
    end

    subgraph Database["Persistence Layer"]
        SQLite[("In-Memory SQLite\nsqlite:///:memory:\n(StaticPool, FK=ON)")]
    end

    User --> ListPage & CreateModal & DetailPage
    ListPage & CreateModal & DetailPage --> ApiClient
    ApiClient -- "HTTP / JSON (Vite Proxy :5173 -> :8000)" --> Router
    Router --> Schemas
    Schemas --> Engine
    Seeder --> Engine
    Engine <--> SQLite
```

### Bid Submission & Auto-Extension Sequence

```mermaid
sequenceDiagram
    actor Supplier
    participant UI as React Auction Details UI
    participant API as FastAPI Router
    participant Engine as Auction Engine
    participant DB as In-Memory SQLite

    Supplier->>UI: Submit Quote (Carrier, Freight, Origin, Dest, Transit, Validity)
    UI->>API: POST /api/rfqs/{id}/bids
    API->>Engine: Validate RFQ status (Active) & lower price rule
    Engine->>DB: Load previous bids & compute pre-bid rankings (L1, L2, ...)
    Engine->>DB: Insert new Bid & recompute post-bid rankings
    Engine->>DB: Log BID_SUBMITTED event

    alt Inside Trigger Window (CurrentClose - X <= now < CurrentClose)
        Engine->>Engine: Evaluate Extension Trigger (BID_RECEIVED / ANY_RANK_CHANGE / L1_RANK_CHANGE)
        alt Trigger Condition Met & CurrentClose < ForcedClose
            Engine->>Engine: new_close = min(CurrentClose + Y, ForcedClose)
            Engine->>DB: Update current_bid_close_time & extension_count
            Engine->>DB: Log AUCTION_EXTENDED with explicit reason
        else Trigger Not Met or Already at ForcedClose
            Engine->>DB: Log EXTENSION_SKIPPED with explanation
        end
    end

    Engine-->>API: BidSubmissionResponse (bid, extension_triggered, updated RFQ)
    API-->>UI: 201 Created
    UI-->>Supplier: Show updated L1 ranking, new countdown & activity log
```

### Architectural Choices

- **In-Memory SQLite (`sqlite:///:memory:` with `StaticPool`)**: Configured with `check_same_thread=False` and `PRAGMA foreign_keys=ON` so all FastAPI request threads share a single transactional in-memory database that initializes and seeds automatically on startup.
- **Deterministic UTC Storage**: All timestamps are normalized to UTC naive datetimes in SQLite and serialized as ISO-8601 `Z` timestamps in API responses, ensuring accurate browser-side local rendering and live 1-second countdowns.
- **Audit-First Activity Log**: Every RFQ creation, bid submission, time extension (including `previous_close_time`, `new_close_time`, `extension_minutes_added`, and human-readable `reason`), skipped extension, and manual force-close is persisted in `auction_activity_logs`.

---

## 2. Database Schema Design (In-Memory SQLite)

### Entity-Relationship Diagram

```mermaid
erDiagram
    RFQS ||--o{ BIDS : "receives"
    RFQS ||--o{ AUCTION_ACTIVITY_LOGS : "records"
    BIDS ||--o{ AUCTION_ACTIVITY_LOGS : "references"

    RFQS {
        INTEGER id PK
        VARCHAR reference_id UK
        VARCHAR name
        TEXT description
        VARCHAR currency
        BOOLEAN is_british_auction
        DATETIME bid_start_time
        DATETIME initial_bid_close_time
        DATETIME current_bid_close_time
        DATETIME forced_bid_close_time
        DATETIME pickup_service_date
        INTEGER trigger_window_minutes
        INTEGER extension_duration_minutes
        VARCHAR extension_trigger_type
        BOOLEAN is_force_closed
        DATETIME force_closed_at
        INTEGER extension_count
        DATETIME created_at
    }

    BIDS {
        INTEGER id PK
        INTEGER rfq_id FK
        VARCHAR carrier_name
        FLOAT freight_charges
        FLOAT origin_charges
        FLOAT destination_charges
        FLOAT total_price
        INTEGER transit_time_days
        DATETIME quote_validity_date
        TEXT notes
        INTEGER rank_at_submission
        BOOLEAN triggered_extension
        DATETIME submitted_at
    }

    AUCTION_ACTIVITY_LOGS {
        INTEGER id PK
        INTEGER rfq_id FK
        INTEGER bid_id FK
        VARCHAR event_type
        VARCHAR actor
        TEXT message
        TEXT reason
        DATETIME previous_close_time
        DATETIME new_close_time
        FLOAT extension_minutes_added
        TEXT metadata_json
        DATETIME created_at
    }
```

### Table Specifications

#### 1. `rfqs`
Stores RFQ metadata, schedule boundaries, and British Auction extension configuration.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Internal surrogate primary key |
| `reference_id` | `VARCHAR(64)` | `UNIQUE, NOT NULL, INDEX` | Business RFQ identifier (e.g., `RFQ-2026-101`) |
| `name` | `VARCHAR(200)` | `NOT NULL` | RFQ title / shipping lane name |
| `description` | `TEXT` | `NULLABLE` | Cargo & Incoterms scope |
| `currency` | `VARCHAR(10)` | `NOT NULL, DEFAULT 'USD'` | ISO currency code (`USD`, `EUR`, `GBP`, `INR`) |
| `is_british_auction` | `BOOLEAN` | `NOT NULL, DEFAULT TRUE` | Enables British Auction auto-extension rules |
| `bid_start_time` | `DATETIME` | `NOT NULL` | Auction opening timestamp (UTC) |
| `initial_bid_close_time` | `DATETIME` | `NOT NULL` | Original scheduled close timestamp (UTC) |
| `current_bid_close_time` | `DATETIME` | `NOT NULL` | Active close timestamp (updates on extensions) |
| `forced_bid_close_time` | `DATETIME` | `NOT NULL` | Hard closing ceiling (`> initial_bid_close_time`) |
| `pickup_service_date` | `DATETIME` | `NOT NULL` | Planned cargo pickup / service date |
| `trigger_window_minutes` | `INTEGER` | `NOT NULL, DEFAULT 10` | $X$: monitoring window before `current_bid_close_time` |
| `extension_duration_minutes` | `INTEGER` | `NOT NULL, DEFAULT 5` | $Y$: minutes added when triggered |
| `extension_trigger_type` | `VARCHAR(32)` | `NOT NULL` | `BID_RECEIVED`, `ANY_RANK_CHANGE`, or `L1_RANK_CHANGE` |
| `is_force_closed` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Flag set on manual buyer force-close |
| `force_closed_at` | `DATETIME` | `NULLABLE` | Timestamp of manual force-close |
| `extension_count` | `INTEGER` | `NOT NULL, DEFAULT 0` | Total auto-extensions applied |
| `created_at` | `DATETIME` | `NOT NULL` | Creation timestamp (UTC) |

#### 2. `bids`
Stores every quote submitted by carriers/suppliers, preserving itemized costs for price-sorted display and leaderboard calculation.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Bid primary key |
| `rfq_id` | `INTEGER` | `FK -> rfqs.id (CASCADE), NOT NULL` | Parent RFQ |
| `carrier_name` | `VARCHAR(150)` | `NOT NULL, INDEX` | Carrier / supplier name |
| `freight_charges` | `FLOAT` | `NOT NULL` | Base freight amount ($\ge 0$) |
| `origin_charges` | `FLOAT` | `NOT NULL` | Origin handling charges ($\ge 0$) |
| `destination_charges` | `FLOAT` | `NOT NULL` | Destination handling charges ($\ge 0$) |
| `total_price` | `FLOAT` | `NOT NULL, INDEX` | Computed `freight + origin + destination` ($> 0$) |
| `transit_time_days` | `INTEGER` | `NOT NULL` | Quoted transit duration in days ($\ge 1$) |
| `quote_validity_date` | `DATETIME` | `NOT NULL` | Quote expiration date |
| `notes` | `TEXT` | `NULLABLE` | Optional supplier remarks |
| `rank_at_submission` | `INTEGER` | `NULLABLE` | Supplier rank (`1`, `2`, `3`...) immediately after submission |
| `triggered_extension` | `BOOLEAN` | `NOT NULL, DEFAULT FALSE` | Whether this bid extended the auction |
| `submitted_at` | `DATETIME` | `NOT NULL, INDEX` | Submission timestamp (UTC) |

#### 3. `auction_activity_logs`
Stores an immutable audit timeline of RFQ lifecycle events, bid submissions, extensions, and extension reasons.

| Column | Type | Constraints | Description |
| :--- | :--- | :--- | :--- |
| `id` | `INTEGER` | `PK, AUTOINCREMENT` | Log entry primary key |
| `rfq_id` | `INTEGER` | `FK -> rfqs.id (CASCADE), NOT NULL` | Parent RFQ |
| `bid_id` | `INTEGER` | `FK -> bids.id (SET NULL), NULLABLE` | Related bid (if applicable) |
| `event_type` | `VARCHAR(32)` | `NOT NULL, INDEX` | `RFQ_CREATED`, `BID_SUBMITTED`, `AUCTION_EXTENDED`, `EXTENSION_SKIPPED`, `FORCE_CLOSED` |
| `actor` | `VARCHAR(150)` | `NULLABLE` | `Buyer`, `System`, or carrier name |
| `message` | `TEXT` | `NOT NULL` | Event summary |
| `reason` | `TEXT` | `NULLABLE` | Explicit reason for extension (or why extension was skipped) |
| `previous_close_time` | `DATETIME` | `NULLABLE` | Close time before extension |
| `new_close_time` | `DATETIME` | `NULLABLE` | Close time after extension |
| `extension_minutes_added` | `FLOAT` | `NULLABLE` | Actual minutes added (reflects forced-close capping) |
| `metadata_json` | `TEXT` | `NULLABLE` | Structured JSON metadata |
| `created_at` | `DATETIME` | `NOT NULL, INDEX` | Event timestamp (UTC) |

---

## 3. British Auction Rules & Extension Engine

### Validation Rules

1. **Schedule Integrity**:
   - `bid_close_time > bid_start_time`
   - `forced_bid_close_time > bid_close_time`
   - `trigger_window_minutes` and `extension_duration_minutes` must be positive integers ($1 \dots 1440$).
2. **Active Bidding Gate**:
   - Bids are rejected if the auction is `Scheduled` (`now < bid_start_time`), `Closed`, or `Force Closed`.
3. **Continuous Price Lowering**:
   - If a carrier already has a bid on the RFQ, their new `total_price` must be **strictly lower** than their existing best bid.
4. **Forced Close Hard Ceiling**:
   - Whenever an extension is triggered, the proposed close time is clamped:
     $$\text{new\_close} = \min(\text{current\_bid\_close\_time} + Y\text{ min},\ \text{forced\_bid\_close\_time})$$
   - Once `current_bid_close_time == forced_bid_close_time`, further bids never extend the auction.

### Extension Trigger Modes (Inside Window $[\text{Close} - X,\ \text{Close})$)

- **`BID_RECEIVED`**: Extends on every valid bid received inside the last $X$ minutes.
- **`ANY_RANK_CHANGE`**: Extends only if the new bid changes the supplier leaderboard order (e.g., `L3 -> L2` or `L2 -> L1`).
- **`L1_RANK_CHANGE`**: Extends only if the lowest-priced supplier (`L1`) changes.

### Dynamic Auction Statuses

- **`Scheduled`**: `now < bid_start_time`
- **`Active`**: `bid_start_time <= now < min(current_bid_close_time, forced_bid_close_time)` and not manually force closed
- **`Closed`**: Natural expiration where `current_bid_close_time < forced_bid_close_time`
- **`Force Closed`**: Manually force-closed by buyer OR extensions reached `forced_bid_close_time` and time expired

---

## 4. REST API Reference

Base URL: `http://127.0.0.1:8000` (Interactive OpenAPI docs available at `/docs`).

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | Health check & in-memory DB status |
| `GET` | `/api/rfqs` | List all RFQs (supports `?status=` and `?search=` filters) |
| `POST` | `/api/rfqs` | Create a new British Auction RFQ with validation rules |
| `GET` | `/api/rfqs/{rfq_id}` | Get RFQ details, `L1/L2/L3` supplier rankings, all bids sorted by price, and activity log |
| `POST` | `/api/rfqs/{rfq_id}/bids` | Submit a supplier quote and run the British Auction extension engine |
| `POST` | `/api/rfqs/{rfq_id}/force-close` | Manually force close an active or scheduled RFQ |

---

## 5. Frontend Features & Design

- **Auction Listing Page**:
  - KPI overview cards (Active Auctions, In Trigger Window, Total Bids, Total Auto-Extensions)
  - Filter by status (`All`, `Active`, `Closed`, `Force Closed`, `Scheduled`) & search by RFQ Name, Reference ID, or L1 Carrier
  - Live 1-second countdowns, extension badges, Current Lowest Bid, Current Bid Close Time, Forced Close Time, and Auction Status
- **Create British Auction RFQ Modal**:
  - Full RFQ & British Auction configuration form with client-side + server-side validation and a 1-click **"Fill Live Window Demo"** preset
- **Auction Details Page**:
  - Live telemetry strip (L1 Bid, Current Close Countdown, Trigger Window live state, Forced Close headroom)
  - **Supplier Ranking Leaderboard (`L1`, `L2`, `L3`, ...)** with cost breakdowns
  - **All Supplier Bids** sorted ascending by total price (Freight, Origin, Destination, Transit Time, Quote Validity)
  - **Submit Supplier Quote Form** with carrier quick-fill chips and live total calculation
  - **Activity Log Timeline** showing bid submissions, time extensions, close-time transitions, and explicit extension reasons

---

## 6. Project Structure

```text
New_PROJECT/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── database.py           # In-memory SQLite engine & StaticPool session setup
│   │   ├── main.py               # FastAPI app, CORS, lifespan schema init & seed
│   │   ├── models.py             # SQLAlchemy ORM models (RFQ, Bid, AuctionActivityLog)
│   │   ├── schemas.py            # Pydantic v2 request/response schemas & validators
│   │   ├── seed.py               # Pre-seeded Active, Closed, and Force Closed demo RFQs
│   │   ├── time_utils.py         # UTC datetime normalization helpers
│   │   ├── routers/
│   │   │   └── rfqs.py           # /api/rfqs REST endpoints
│   │   └── services/
│   │       └── auction_engine.py # Ranking, status evaluation & extension engine
│   ├── tests/
│   │   └── test_auction_engine.py
│   ├── pytest.ini
│   └── requirements.txt
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js            # Proxies /api -> http://127.0.0.1:8000
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       ├── index.css
│       ├── main.jsx
│       ├── components/
│       │   ├── AuctionDetailPage.jsx
│       │   ├── AuctionListPage.jsx
│       │   ├── CreateRfqModal.jsx
│       │   └── StatusBadge.jsx
│       └── utils/
│           └── formatters.js
└── README.md
```

---

## 7. Setup & Running Locally

### Prerequisites
- Python 3.11+ (tested with Python 3.13)
- Node.js 18+ and npm

### 1. Start the Backend (FastAPI + In-Memory SQLite)

```bash
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

The API will start on `http://127.0.0.1:8000` with pre-seeded demo RFQs (including active RFQs already inside their trigger window for immediate testing). OpenAPI Swagger docs are at `http://127.0.0.1:8000/docs`.

### 2. Start the Frontend (React + Vite)

In a new terminal:

```bash
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173` in your browser.

---

## 8. Running Tests

```bash
cd backend
pytest -v
```
