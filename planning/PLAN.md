# FinAlly — AI Trading Workstation

## Project Specification

## 1. Vision

FinAlly (Finance Ally) is a visually stunning AI-powered trading workstation that streams live market data, lets users trade a simulated portfolio, and integrates an LLM chat assistant that can analyze positions and execute trades on the user's behalf. It looks and feels like a modern Bloomberg terminal with an AI copilot.

This is the capstone project for an agentic AI coding course. It is built entirely by Coding Agents demonstrating how orchestrated AI agents can produce a production-quality full-stack application. Agents interact through files in `planning/`.

## 2. User Experience

### First Launch

The user runs a single Docker command (or a provided start script). A browser opens to `http://localhost:8000`. No login, no signup. They immediately see:

- A watchlist of 10 default tickers with live-updating prices in a grid
- $10,000 in virtual cash
- A dark, data-rich trading terminal aesthetic
- An AI chat panel ready to assist

### What the User Can Do

- **Watch prices stream** — prices flash green (uptick) or red (downtick) with subtle CSS animations that fade
- **View sparkline mini-charts** — price action beside each ticker in the watchlist, accumulated on the frontend from the SSE stream since page load (sparklines fill in progressively)
- **Click a ticker** to see a larger detailed chart in the main chart area
- **Buy and sell shares** — market orders only, instant fill at current price, no fees, no confirmation dialog
- **Monitor their portfolio** — a heatmap (treemap) showing positions sized by weight and colored by P&L, plus a P&L chart tracking total portfolio value over time
- **View a positions table** — ticker, quantity, average cost, current price, unrealized P&L, % change
- **Chat with the AI assistant** — ask about their portfolio, get analysis, and have the AI execute trades and manage the watchlist through natural language
- **Manage the watchlist** — add/remove tickers manually or via the AI chat

### Visual Design

- **Dark theme**: backgrounds around `#0d1117` or `#1a1a2e`, muted gray borders, no pure black
- **Price flash animations**: brief green/red background highlight on price change, fading over ~500ms via CSS transitions
- **Connection status indicator**: a small colored dot in the header, driven by `EventSource.readyState`: green = `OPEN`, yellow = `CONNECTING` (reconnecting), red = `CLOSED`
- **Professional, data-dense layout**: inspired by Bloomberg/trading terminals — every pixel earns its place
- **Responsive but desktop-first**: optimized for wide screens, functional on tablet

### Color Scheme
- Accent Yellow: `#ecad0a`
- Blue Primary: `#209dd7`
- Purple Secondary: `#753991` (submit buttons)

## 3. Architecture Overview

### Single Container, Single Port

```
┌─────────────────────────────────────────────────┐
│  Docker Container (port 8000)                   │
│                                                 │
│  FastAPI (Python/uv)                            │
│  ├── /api/*          REST endpoints             │
│  ├── /api/stream/*   SSE streaming              │
│  └── /*              Static file serving        │
│                      (Next.js export)           │
│                                                 │
│  SQLite database (volume-mounted)               │
│  Background task: market data polling/sim       │
└─────────────────────────────────────────────────┘
```

- **Frontend**: Next.js with TypeScript, built as a static export (`output: 'export'`), served by FastAPI as static files
- **Backend**: FastAPI (Python), managed as a `uv` project
- **Database**: SQLite, single file at `db/finally.db`, volume-mounted for persistence
- **Real-time data**: Server-Sent Events (SSE) — simpler than WebSockets, one-way server→client push, works everywhere
- **AI integration**: LiteLLM → OpenRouter (Cerebras for fast inference), with structured outputs for trade execution
- **Market data**: Environment-variable driven — simulator by default, real data via Massive API if key provided

### Why These Choices

| Decision | Rationale |
|---|---|
| SSE over WebSockets | One-way push is all we need; simpler, no bidirectional complexity, universal browser support |
| Static Next.js export | Single origin, no CORS issues, one port, one container, simple deployment |
| SQLite over Postgres | No auth = no multi-user = no need for a database server; self-contained, zero config |
| Single Docker container | Students run one command; no docker-compose, no service orchestration |
| uv for Python | Fast, modern Python project management; reproducible lockfile; what students should learn |
| Market orders only | Eliminates order book, limit order logic, partial fills — dramatically simpler portfolio math |

---

## 4. Directory Structure

```
finally/
├── frontend/                 # Next.js TypeScript project (static export)
├── backend/                  # FastAPI uv project (Python)
│   └── app/
│       ├── market/           # Market data (complete)
│       └── db/               # Schema definitions, seed data, lazy init
├── planning/                 # Project-wide documentation for agents
│   ├── PLAN.md               # This document
│   └── ...                   # Additional agent reference docs
├── scripts/
│   ├── start_mac.sh          # Launch Docker container (macOS/Linux)
│   ├── stop_mac.sh           # Stop Docker container (macOS/Linux)
│   ├── start_windows.ps1     # Launch Docker container (Windows PowerShell)
│   └── stop_windows.ps1      # Stop Docker container (Windows PowerShell)
├── test/                     # Playwright E2E tests (run from host)
├── db/                       # SQLite file location for local (non-Docker) runs
│   └── .gitkeep              # Directory exists in repo; finally.db is gitignored
├── Dockerfile                # Multi-stage build (Node → Python)
├── .env                      # Environment variables (gitignored, .env.example committed)
└── .gitignore
```

### Key Boundaries

- **`frontend/`** is a self-contained Next.js project. It knows nothing about Python. It talks to the backend via `/api/*` endpoints and `/api/stream/*` SSE endpoints. Internal structure is up to the Frontend Engineer agent.
- **`backend/`** is a self-contained uv project with its own `pyproject.toml`. All code lives under `backend/app/`. It owns all server logic including database initialization, schema, seed data, API routes, SSE streaming, market data, and LLM integration. Internal structure is up to the Backend/Market Data agents.
- **`backend/app/db/`** contains schema SQL definitions and seed logic. The backend lazily initializes the database at startup — creating tables and seeding default data if the SQLite file doesn't exist or is empty.
- **`db/`** at the top level holds the SQLite file (`db/finally.db`) for local runs only. In Docker the database lives in the named volume `finally-data`, mounted at `/app/db` (§11); the repo's `db/` directory is not mounted.
- **`planning/`** contains project-wide documentation, including this plan. All agents reference files here as the shared contract.
- **`test/`** contains Playwright E2E tests, run from the host against the running app container. Unit tests live within `frontend/` and `backend/` respectively, following each framework's conventions.
- **`scripts/`** contains start/stop scripts that wrap Docker commands.

---

## 5. Environment Variables

```bash
# OpenRouter API key for LLM chat (required unless LLM_MOCK=true)
OPENROUTER_API_KEY=your-openrouter-api-key-here

# Optional: Massive (Polygon.io) API key for real market data
# If not set, the built-in market simulator is used (recommended for most users)
MASSIVE_API_KEY=

# Optional: Set to "true" for deterministic mock LLM responses (testing, no API key needed)
LLM_MOCK=false

# Optional: SQLite file path. Default: ../db/finally.db (relative to backend/)
# Leave commented out: a value here overrides the Dockerfile's /app/db/finally.db
# DB_PATH=
```

### Behavior

- If `MASSIVE_API_KEY` is set and non-empty → backend uses Massive REST API for market data
- If `MASSIVE_API_KEY` is absent or empty → backend uses the built-in market simulator
- If `LLM_MOCK=true` → backend returns deterministic mock LLM responses (see §9); `OPENROUTER_API_KEY` is not needed
- If `DB_PATH` is absent or empty → backend uses `../db/finally.db` relative to `backend/`, which is `/app/db/finally.db` in Docker (§11), so a blank value never points SQLite at a temporary database
- `.env` lives in the project root. In Docker it is passed with `--env-file`; for local runs the backend loads it with `python-dotenv`

---

## 6. Market Data

*Status: complete. See `planning/MARKET_DATA_SUMMARY.md` and `backend/CLAUDE.md`.*

### Two Implementations, One Interface

Both the simulator and the Massive client implement the same abstract interface. The backend selects which to use based on the environment variable. All downstream code (SSE streaming, price cache, frontend) is agnostic to the source.

### Simulator (Default)

- Generates prices using geometric Brownian motion (GBM) with configurable drift and volatility per ticker
- Updates at ~500ms intervals
- Correlated moves across tickers (e.g., tech stocks move together)
- Occasional random "events" — sudden 2-5% moves on a ticker for drama
- Starts from realistic seed prices (e.g., AAPL ~$190, GOOGL ~$175, etc.); unknown tickers get a random seed price between $50 and $300
- A newly added ticker gets a price in the cache immediately
- Runs as an in-process background task — no external dependencies

### Massive API (Optional)

- REST API polling (not WebSocket) — simpler, works on all tiers
- Polls for all tracked tickers on a configurable interval
- Paid plans (Starter and above): one snapshot call for all tickers every 15 seconds by default. Prices are 15 minutes delayed on Starter and Developer, real-time on Advanced
- Free plan (Basic): no snapshot access, so the source switches automatically to end-of-day closes, loaded once per day. Prices are real but do not move during the day
- See `planning/MASSIVE_API.md` for plans and endpoints
- Parses REST response into the same format as the simulator
- A newly added ticker has no price until the next poll; an invalid symbol never gets one

### Tracked Tickers

The market data source tracks the **union of watchlist tickers and held tickers**, so every open position always has a price.

- Adding to the watchlist → `source.add_ticker()`
- Removing from the watchlist → `source.remove_ticker()` **only if** there is no open position in it
- Selling a position to zero → `source.remove_ticker()` **only if** it is not on the watchlist
- At startup → `source.start(watchlist ∪ held tickers)`

### Shared Price Cache

- A single background task (simulator or Massive poller) writes to an in-memory price cache
- The cache holds the latest price, previous price, and timestamp for each ticker
- SSE streams read from this cache and push updates to connected clients
- This architecture supports future multi-user scenarios without changes to the data layer

### SSE Streaming

- Endpoint: `GET /api/stream/prices`
- Long-lived SSE connection; client uses native `EventSource` API
- Each event (~500ms, sent only when prices changed) is one JSON object containing **all** tracked tickers, keyed by ticker
- Client handles reconnection automatically (server sends `retry: 1000`)

Event payload:

```json
{
  "AAPL": {
    "ticker": "AAPL",
    "price": 190.52,
    "previous_price": 190.41,
    "timestamp": 1765440000.123,
    "change": 0.11,
    "change_percent": 0.058,
    "direction": "up"
  }
}
```

- `timestamp` is Unix seconds (float)
- `change` / `change_percent` / `direction` are relative to the previous tick (drives the flash animation)
- This payload is what the existing code sends; no backend changes are needed

---

## 7. Database

### SQLite with Lazy Initialization

At startup the backend checks for the SQLite database at `DB_PATH`. If the file doesn't exist or tables are missing, it creates the schema. It seeds default data only when `users_profile` has no row, so a watchlist the user has emptied stays empty after a restart. This means:

- No separate migration step
- No manual database setup
- Fresh Docker volumes start with a clean, seeded database automatically

### Schema

All tables include a `user_id` column defaulting to `"default"` (in `users_profile` the key is `id`). This is hardcoded for now (single-user): every query uses `"default"` and there is no user abstraction. It enables future multi-user support without schema migration.

**users_profile** — User state (cash balance)
- `id` TEXT PRIMARY KEY (default: `"default"`)
- `cash_balance` REAL (default: `10000.0`)
- `created_at` TEXT (ISO timestamp)

**watchlist** — Tickers the user is watching
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `added_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`

**positions** — Current holdings (one row per ticker per user; the row is deleted when quantity reaches zero)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `quantity` REAL (fractional shares supported)
- `avg_cost` REAL
- `updated_at` TEXT (ISO timestamp)
- UNIQUE constraint on `(user_id, ticker)`

**trades** — Trade history (append-only log)
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `ticker` TEXT
- `side` TEXT (`"buy"` or `"sell"`)
- `quantity` REAL (fractional shares supported)
- `price` REAL
- `executed_at` TEXT (ISO timestamp)

**portfolio_snapshots** — Portfolio value over time (for P&L chart). Recorded once at startup, every 30 seconds by a background task, and immediately after each trade execution. A snapshot is skipped while any holding has no price, so a quote outage never shows up as a loss on the chart. No pruning (~2,880 rows/day is fine for SQLite).
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `total_value` REAL
- `recorded_at` TEXT (ISO timestamp)

**chat_messages** — Conversation history with LLM
- `id` TEXT PRIMARY KEY (UUID)
- `user_id` TEXT (default: `"default"`)
- `role` TEXT (`"user"` or `"assistant"`)
- `content` TEXT
- `actions` TEXT (JSON — the `actions` array from the chat response, see §8; null for user messages)
- `created_at` TEXT (ISO timestamp)

### Default Seed Data

- One user profile: `id="default"`, `cash_balance=10000.0`
- Ten watchlist entries: AAPL, GOOGL, MSFT, AMZN, TSLA, NVDA, META, JPM, V, NFLX

---

## 8. API Endpoints

### Conventions

- All request/response bodies are JSON
- Tickers are normalized to uppercase; valid tickers are 1–5 letters (`^[A-Z]{1,5}$`)
- Errors use the shape `{"detail": "Insufficient cash: need $1,950.00, have $1,000.00"}`, where `detail` is always a string, with HTTP 400 (validation/business rule) or 404 (not found)
- FastAPI returns 422 for request validation errors by default; a `RequestValidationError` handler converts these to the 400 shape above

### Market Data
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/stream/prices` | SSE stream of live price updates (payload in §6) |

### Portfolio
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/portfolio` | Current positions, cash balance, total value, unrealized P&L |
| POST | `/api/portfolio/trade` | Execute a trade: `{ticker, quantity, side}` |
| GET | `/api/portfolio/history` | Portfolio value snapshots over time (for P&L chart) |

`GET /api/portfolio`:

```json
{
  "cash_balance": 8095.00,
  "total_value": 10047.50,
  "unrealized_pnl": 47.50,
  "valuation_complete": true,
  "positions": [
    {
      "ticker": "AAPL",
      "quantity": 10,
      "avg_cost": 190.50,
      "current_price": 195.25,
      "market_value": 1952.50,
      "unrealized_pnl": 47.50,
      "pnl_percent": 2.49
    }
  ]
}
```

A held ticker can lack a price (e.g. Massive's first poll failed). Its `current_price`, `market_value`, `unrealized_pnl` and `pnl_percent` are then `null`, it is left out of `total_value` and `unrealized_pnl`, and `valuation_complete` is `false`.

`POST /api/portfolio/trade` — request `{"ticker": "AAPL", "quantity": 10, "side": "buy"}`. Success returns the executed trade:

```json
{"id": "uuid", "ticker": "AAPL", "side": "buy", "quantity": 10, "price": 190.50, "executed_at": "2026-12-11T14:30:00Z"}
```

Trade rules:
- `quantity` is rounded to 4 decimal places and must then be > 0; the held quantity is also rounded to 4 decimal places after each trade, so selling everything leaves exactly zero
- On a buy, a ticker not on the watchlist is added to it automatically before the trade executes (same validation as `POST /api/watchlist`). A sell never adds to the watchlist, so selling an unwatched holding to zero stops tracking it (§6)
- The ticker must then have a price in the cache; otherwise 400 `"No price available for X"`. With the simulator a newly added ticker is priced immediately; with Massive it fails until the next poll, but the ticker stays on the watchlist so a retry works
- Buy: requires `cash_balance >= quantity × price`; new `avg_cost` = weighted average of old and new
- Sell: requires `quantity <= held quantity`; `avg_cost` unchanged; the position row is deleted when quantity reaches zero
- The checks and all writes for a trade (cash, position, trade log, snapshot) run in one SQLite write transaction (`BEGIN IMMEDIATE`), so simultaneous trades cannot overspend or oversell. Manual and chat trades share the same function
- The automatic watchlist add happens before that transaction, so the ticker stays on the watchlist even if the buy is rejected
- Each trade records a portfolio snapshot

`GET /api/portfolio/history`:

```json
[{"total_value": 10000.00, "recorded_at": "2026-12-11T14:00:00Z"}]
```

### Watchlist
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/watchlist` | Current watchlist tickers with latest prices |
| POST | `/api/watchlist` | Add a ticker: `{ticker}` |
| DELETE | `/api/watchlist/{ticker}` | Remove a ticker |

- `GET` returns `[{"ticker": "AAPL", "price": 190.52}]`; `price` is `null` when not yet known
- `POST` returns `{"ticker": "PYPL"}`; idempotent (adding an existing ticker is not an error); 400 for an invalid ticker format
- `DELETE` returns `{"ticker": "PYPL"}`; idempotent

### Chat
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/chat` | Recent conversation history (to restore the chat panel on page load) |
| POST | `/api/chat` | Send a message, receive complete JSON response (message + executed actions) |

`GET /api/chat` returns the last 50 messages, oldest first:

```json
[
  {"id": "uuid", "role": "user", "content": "Buy 10 shares of AAPL", "actions": null, "created_at": "2026-12-11T14:30:00Z"},
  {"id": "uuid", "role": "assistant", "content": "Buying 10 shares of AAPL.", "actions": [{"type": "trade", "ticker": "AAPL", "side": "buy", "quantity": 10, "status": "executed", "price": 190.50, "error": null}], "created_at": "2026-12-11T14:30:01Z"}
]
```

`POST /api/chat` request `{"message": "Buy 10 shares of AAPL"}`. Response (always HTTP 200):

```json
{
  "message": "Buying 10 shares of AAPL.",
  "actions": [
    {"type": "trade", "ticker": "AAPL", "side": "buy", "quantity": 10, "status": "executed", "price": 190.50, "error": null},
    {"type": "watchlist", "ticker": "BRK.B", "action": "add", "status": "failed", "error": "Invalid ticker"}
  ]
}
```

### System
| Method | Path | Description |
|--------|------|-------------|
| GET | `/api/health` | Health check (for Docker/deployment): `{"status": "ok"}` |

---

## 9. LLM Integration

When writing code to make calls to LLMs, use cerebras-inference skill to use LiteLLM via OpenRouter to the `openrouter/openai/gpt-oss-120b` model with Cerebras as the inference provider. Structured Outputs should be used to interpret the results.

There is an OPENROUTER_API_KEY in the .env file in the project root.

### How It Works

When the user sends a chat message, the backend:

1. Loads the user's current portfolio context (cash, positions with P&L, watchlist with live prices, total portfolio value)
2. Loads the last 20 messages from the `chat_messages` table
3. Constructs a prompt with a system message, portfolio context, conversation history, and the user's new message
4. Calls the LLM via LiteLLM → OpenRouter, requesting structured output, using the cerebras-inference skill
5. Parses the complete structured JSON response
6. Auto-executes watchlist changes first, then trades (so the AI can add a ticker and buy it in one response)
7. Stores the user message and the assistant message (with its `actions`) in `chat_messages`
8. Returns the complete JSON response to the frontend (no token-by-token streaming — Cerebras inference is fast enough that a loading indicator is sufficient)

There is exactly one LLM call per user message.

### Structured Output Schema

The LLM is instructed to respond with JSON matching this schema:

```json
{
  "message": "Your conversational response to the user",
  "trades": [
    {"ticker": "AAPL", "side": "buy", "quantity": 10}
  ],
  "watchlist_changes": [
    {"ticker": "PYPL", "action": "add"}
  ]
}
```

- `message` (required): The conversational text shown to the user. It is written before any action runs, so it states intent ("Buying 10 shares of AAPL"), never a result or fill price; `actions` is the only source of truth for what happened
- `trades` (optional): Array of trades to auto-execute. Each trade goes through the same validation as manual trades (§8)
- `watchlist_changes` (optional): Array of watchlist modifications (`"add"` or `"remove"`)

### Auto-Execution

Trades specified by the LLM execute automatically — no confirmation dialog. This is a deliberate design choice:
- It's a simulated environment with fake money, so the stakes are zero
- It creates an impressive, fluid demo experience
- It demonstrates agentic AI capabilities — the core theme of the course

### Error Handling

- **A trade or watchlist change fails validation** (e.g., insufficient cash): it is returned in `actions` with `"status": "failed"` and an `error` string. The frontend shows it inline. No second LLM call is made.
- **The LLM call fails or returns malformed JSON**: the response is a friendly assistant message (e.g., "Sorry, I couldn't process that — please try again."), with no actions executed, still HTTP 200.

### System Prompt Guidance

The LLM should be prompted as "FinAlly, an AI trading assistant" with instructions to:
- Analyze portfolio composition, risk concentration, and P&L
- Suggest trades with reasoning
- Execute trades when the user asks or agrees
- Describe trades and watchlist changes as intent, never as completed, since they run after the message is written
- Change the watchlist only when the user asks, or when recommending a ticker and saying so in the message
- Be concise and data-driven in responses
- Always respond with valid structured JSON

### LLM Mock Mode

When `LLM_MOCK=true`, the backend returns deterministic mock responses instead of calling OpenRouter:

- A message starting with "buy" (case-insensitive) → `{"message": "Buying 1 share of AAPL.", "trades": [{"ticker": "AAPL", "side": "buy", "quantity": 1}]}`
- Any other message → `{"message": "This is a mock response from FinAlly."}` with no actions

Mock responses go through the same execution path as real ones. This enables:
- Fast, free, reproducible E2E tests
- Development without an API key
- CI/CD pipelines

---

## 10. Frontend Design

### Layout

The frontend is a single-page application with a dense, terminal-inspired layout. The specific component architecture and layout system is up to the Frontend Engineer, but the UI should include these elements:

- **Watchlist panel** — grid/table of watched tickers with: ticker symbol, current price (flashing green/red on change), change % since page load (computed on the client from the first SSE price received for that ticker, the same window as the sparkline), and a sparkline mini-chart (accumulated from SSE since page load)
- **Main chart area** — larger chart for the currently selected ticker, with at minimum price over time. Clicking a ticker in the watchlist selects it here.
- **Portfolio heatmap** — treemap visualization where each rectangle is a position, sized by portfolio weight, colored by P&L (green = profit, red = loss)
- **P&L chart** — line chart showing total portfolio value over time, using data from `/api/portfolio/history`
- **Positions table** — tabular view of all positions: ticker, quantity, avg cost, current price, unrealized P&L, % change
- **Trade bar** — simple input area: ticker field, quantity field, buy button, sell button. Market orders, instant fill. API errors are shown inline.
- **AI chat panel** — docked/collapsible sidebar. History restored from `GET /api/chat` on page load. Message input, scrolling conversation history, loading indicator while waiting for LLM response. Each action is shown inline as a confirmation (executed) or error (failed).
- **Header** — portfolio total value (updating live; marked as incomplete while any holding has no price), connection status indicator, cash balance

### Data Flow

- Live prices come only from the SSE stream
- Portfolio data comes from `GET /api/portfolio`, fetched on load and re-fetched after every trade and every chat response
- Header total value and positions' current price/P&L are computed on the client from the last portfolio fetch plus live SSE prices: `cash + Σ quantity × live price`

### Technical Notes

- Use `EventSource` for SSE connection to `/api/stream/prices`
- Recharts for all charts (main chart, sparklines, P&L line chart, treemap) — one library
- Price flash effect: on receiving a new price, briefly apply a CSS class with background color transition, then remove it
- All API calls go to the same origin (`/api/*`) — no CORS configuration needed
- Tailwind CSS for styling with a custom dark theme

---

## 11. Docker & Deployment

### Multi-Stage Dockerfile

```
Stage 1: Node 20 slim
  - Copy frontend/
  - npm install && npm run build (produces static export)

Stage 2: Python 3.12 slim
  - Install uv
  - Copy backend/ to /app/backend (so the default ../db/finally.db is /app/db/finally.db)
  - uv sync (install Python dependencies from lockfile)
  - Copy frontend build output into a static/ directory
  - ENV DB_PATH=/app/db/finally.db
  - Expose port 8000
  - CMD: uvicorn serving FastAPI app
```

FastAPI serves the static frontend files and all API routes on port 8000. The static directory is mounted **last** (`StaticFiles(directory="static", html=True)` at `/`) so `/api/*` routes take precedence. There is only one page, so no SPA fallback routing is needed.

### Docker Volume

The SQLite database persists via a named Docker volume:

```bash
docker run -v finally-data:/app/db -p 127.0.0.1:8000:8000 --env-file .env finally
```

The named volume `finally-data` is mounted at `/app/db`, where the backend writes `finally.db`. The project's `db/` directory is not mounted; it is only used for local runs.

### Start/Stop Scripts

**`scripts/start_mac.sh`** (macOS/Linux):
- Builds the Docker image if not already built (or if `--build` flag passed)
- Runs the container with the volume mount, port mapping (bound to `127.0.0.1`, since the app has no login), and `.env` file
- Prints the URL to access the app
- Optionally opens the browser

**`scripts/stop_mac.sh`** (macOS/Linux):
- Stops and removes the running container
- Does NOT remove the volume (data persists)

**`scripts/start_windows.ps1`** / **`scripts/stop_windows.ps1`**: PowerShell equivalents for Windows.

All scripts should be idempotent — safe to run multiple times.

### Optional Cloud Deployment

The container is designed to deploy to AWS App Runner, Render, or any container platform. A Terraform configuration for App Runner may be provided in a `deploy/` directory as a stretch goal, but is not part of the core build.

---

## 12. Testing Strategy

### Unit Tests (within `frontend/` and `backend/`)

**Backend (pytest)**:
- Market data: simulator generates valid prices, GBM math is correct, Massive API response parsing works, both implementations conform to the abstract interface
- Portfolio: trade execution logic, weighted average cost, P&L calculations, edge cases (selling more than owned, buying with insufficient cash, selling at a loss, selling to zero including fractional quantities, simultaneous buys cannot overspend, no price available, buying an unwatched ticker adds it to the watchlist, selling an unwatched holding does not)
- Valuation: a holding with no price gives `valuation_complete: false` and no snapshot; after a failed first Massive poll and a recovery, history contains no partial valuation
- Tracked tickers: removing a held ticker from the watchlist keeps its price; a partial sale of an unwatched position keeps it tracked but unwatched; selling it to zero stops tracking it
- LLM: structured output parsing handles all valid schemas, graceful handling of malformed responses, failed actions reported per action, mock mode responses
- API routes: correct status codes, response shapes, error handling

**Frontend** — pure logic only (E2E covers the user flows):
- Portfolio calculations (live total value, P&L)
- Price flash trigger on price change
- Change % since page load

### E2E Tests (in `test/`)

**Infrastructure**: Playwright runs from `test/` on the host against the running app container (started with `LLM_MOCK=true`). Browser dependencies stay out of the production image.

**Key Scenarios**:
- Fresh start: default watchlist appears, $10k balance shown, prices are streaming
- Add and remove a ticker from the watchlist
- Buy shares: cash decreases, position appears, portfolio updates
- Sell shares: cash increases, position updates or disappears
- Portfolio visualization: heatmap renders with correct colors, P&L chart has data points
- AI chat (mocked): send "buy", receive a response, trade execution appears inline; after reload the conversation is still shown
- SSE resilience: disconnect and verify reconnection
