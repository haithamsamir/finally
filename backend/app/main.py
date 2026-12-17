"""FastAPI application: lifespan wiring, routes, SSE and static frontend."""

import asyncio
import contextlib
from contextlib import asynccontextmanager
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parents[2] / ".env")

from fastapi import FastAPI, Request  # noqa: E402
from fastapi.exceptions import RequestValidationError  # noqa: E402
from fastapi.responses import JSONResponse  # noqa: E402
from fastapi.staticfiles import StaticFiles  # noqa: E402

from app import db  # noqa: E402
from app.api.routes import router as api_router  # noqa: E402
from app.llm.routes import router as chat_router  # noqa: E402
from app.market import PriceCache, create_market_data_source, create_stream_router  # noqa: E402
from app.portfolio import service  # noqa: E402

STATIC_DIR = Path(__file__).resolve().parents[1] / "static"
SNAPSHOT_INTERVAL = 30.0

price_cache = PriceCache()


async def snapshot_loop() -> None:
    """Record a portfolio snapshot every SNAPSHOT_INTERVAL seconds."""
    while True:
        await asyncio.sleep(SNAPSHOT_INTERVAL)
        service.snapshot()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Init DB, start market data, take the startup snapshot, run the snapshot task."""
    db_path = db.get_db_path()
    with contextlib.closing(db.connect(db_path)) as conn:
        db.init_db(conn)
    source = create_market_data_source(price_cache)
    service.init(db_path, price_cache, source)
    await source.start(service.tracked_tickers())
    service.snapshot()
    task = asyncio.create_task(snapshot_loop())
    yield
    task.cancel()
    await source.stop()


app = FastAPI(title="FinAlly", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    """Convert 422 validation errors into the 400 {"detail": str} shape."""
    err = exc.errors()[0]
    field = ".".join(str(p) for p in err["loc"] if p != "body")
    return JSONResponse({"detail": f"{field}: {err['msg']}" if field else err["msg"]}, 400)


app.include_router(api_router)
app.include_router(chat_router)
app.include_router(create_stream_router(price_cache))
if STATIC_DIR.is_dir():
    app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
