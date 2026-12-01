from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .database import SessionLocal, init_db
from .routers.rfqs import router as rfqs_router
from .seed import seed_demo_data


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    db = SessionLocal()
    try:
        seed_demo_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="British Auction RFQ System API",
    description=(
        "FastAPI + In-Memory SQLite backend for Request for Quotation (RFQ) "
        "competitive reverse bidding with British Auction auto-extensions and forced close rules."
    ),
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rfqs_router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {"status": "ok", "database": "sqlite:///:memory:"}
