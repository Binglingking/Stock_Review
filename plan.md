# StockReview Implementation Plan

## 1. Project Directory Structure

```
D:\mimocode\StockReview/
├── docker-compose.yml
├── .env.example
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── alembic.ini
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                 # FastAPI app entry
│   │   ├── config.py               # Settings (env vars)
│   │   ├── database.py             # SQLAlchemy engine/session
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── stock_pool.py
│   │   │   ├── price_track.py
│   │   │   ├── holding.py
│   │   │   └── review_note.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── stock_pool.py       # Pydantic request/response
│   │   │   ├── price_track.py
│   │   │   ├── holding.py
│   │   │   ├── review_note.py
│   │   │   └── dashboard.py
│   │   ├── api/
│   │   │   ├── __init__.py
│   │   │   ├── router.py           # Top-level router
│   │   │   ├── stock_pool.py
│   │   │   ├── holding.py
│   │   │   ├── dashboard.py
│   │   │   ├── review_note.py
│   │   │   └── sync.py             # AKShare data sync
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── stock_pool.py       # Pool business logic
│   │   │   ├── holding.py          # Cost calc, P&L logic
│   │   │   ├── price_sync.py       # AKShare integration
│   │   │   ├── analytics.py        # Dashboard aggregations
│   │   │   └── review_note.py
│   │   ├── tasks/
│   │   │   ├── __init__.py
│   │   │   └── scheduler.py        # APScheduler for daily sync
│   │   └── utils/
│   │       ├── __init__.py
│   │       └── helpers.py          # T+N calc, hit judgment
│   └── tests/
│       ├── conftest.py
│       ├── test_models.py
│       ├── test_stock_pool.py
│       ├── test_holding.py
│       ├── test_analytics.py
│       └── test_price_sync.py
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── vite.config.js
│   ├── index.html
│   ├── src/
│   │   ├── main.js
│   │   ├── App.vue
│   │   ├── router/
│   │   │   └── index.js
│   │   ├── api/
│   │   │   ├── request.js          # Axios instance
│   │   │   ├── stockPool.js
│   │   │   ├── holding.js
│   │   │   ├── dashboard.js
│   │   │   └── reviewNote.js
│   │   ├── views/
│   │   │   ├── Dashboard.vue
│   │   │   ├── StockPool.vue
│   │   │   ├── Holding.vue
│   │   │   ├── ReviewNote.vue
│   │   │   └── Settings.vue
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   │   ├── BottomNav.vue
│   │   │   │   └── AppLayout.vue
│   │   │   ├── stock/
│   │   │   │   ├── PoolTable.vue
│   │   │   │   ├── PoolForm.vue
│   │   │   │   └── KLineChart.vue
│   │   │   ├── holding/
│   │   │   │   ├── HoldingTable.vue
│   │   │   │   ├── TradeHistory.vue
│   │   │   │   └── ClosedReview.vue
│   │   │   ├── dashboard/
│   │   │   │   ├── StatCards.vue
│   │   │   │   ├── StrategyChart.vue
│   │   │   │   ├── SectorHeatmap.vue
│   │   │   │   ├── MonthlyTrend.vue
│   │   │   │   └── TopBottomRank.vue
│   │   │   ├── review/
│   │   │   │   ├── Timeline.vue
│   │   │   │   ├── NoteCard.vue
│   │   │   │   └── NoteEditor.vue
│   │   │   └── common/
│   │   │       ├── StatCard.vue
│   │   │       └── TagFilter.vue
│   │   ├── composables/
│   │   │   ├── useStockPool.js
│   │   │   ├── useHolding.js
│   │   │   └── useDashboard.js
│   │   ├── stores/
│   │   │   └── app.js              # Pinia store
│   │   ├── styles/
│   │   │   └── variables.css       # CSS custom properties
│   │   └── utils/
│   │       ├── format.js           # Number/date formatting
│   │       └── constants.js
│   └── public/
└── data/                           # SQLite volume mount
    └── .gitkeep
```

---

## 2. Database Schema (SQLAlchemy Models)

### stock_pool
```python
class StockPool(Base):
    __tablename__ = "stock_pool"
    id = Column(Integer, primary_key=True, autoincrement=True)
    pool_type = Column(String(10), nullable=False, index=True)   # leader/funnel/watch
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(20), nullable=False)
    add_date = Column(String(10), nullable=False)                 # YYYY-MM-DD
    add_price = Column(Float, nullable=False)
    predict_direction = Column(String(10), nullable=False)        # up/down/shock
    target_price = Column(Float)
    stop_price = Column(Float)
    confidence = Column(Integer)                                  # 1-5
    tags = Column(String(200))                                    # comma-separated
    reason = Column(Text)
    status = Column(String(10), default="tracking")               # tracking/closed
    created_at = Column(String(30), default=func.now())
```

### price_track
```python
class PriceTrack(Base):
    __tablename__ = "price_track"
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False, index=True)
    trade_date = Column(String(10), nullable=False)
    close_price = Column(Float, nullable=False)
    __table_args__ = (UniqueConstraint("stock_code", "trade_date"),)
```

### holding
```python
class Holding(Base):
    __tablename__ = "holding"
    id = Column(Integer, primary_key=True, autoincrement=True)
    stock_code = Column(String(10), nullable=False, index=True)
    stock_name = Column(String(20), nullable=False)
    action = Column(String(4), nullable=False)                    # buy/sell
    trade_date = Column(String(10), nullable=False)
    price = Column(Float, nullable=False)
    quantity = Column(Integer, nullable=False)
    fee = Column(Float, default=0)
    note = Column(Text)
    created_at = Column(String(30), default=func.now())
```

### review_note
```python
class ReviewNote(Base):
    __tablename__ = "review_note"
    id = Column(Integer, primary_key=True, autoincrement=True)
    ref_type = Column(String(10), nullable=False, index=True)     # pool/holding/daily
    ref_id = Column(Integer)
    note_date = Column(String(10), nullable=False, index=True)
    title = Column(String(100), nullable=False)
    content = Column(Text)
    error_tags = Column(String(200))
    created_at = Column(String(30), default=func.now())
```

**Migration**: Use Alembic. Initial migration creates all 4 tables. Seed with `alembic upgrade head`.

---

## 3. Backend API Design

Base URL: `/api/v1`

### 3.1 Stock Pool (`/api/v1/pool`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/pool` | List pool records (query: `pool_type`, `status`, `page`, `size`) |
| GET | `/pool/{id}` | Get single record with T+N data |
| POST | `/pool` | Create pool record |
| PUT | `/pool/{id}` | Update pool record |
| DELETE | `/pool/{id}` | Delete pool record |
| POST | `/pool/{id}/close` | Mark as closed |
| GET | `/pool/stats` | Pool statistics (hit rates by T+N) |

**Response enrichment**: Each list item includes computed `t1_return`, `t3_return`, `t7_return`, `t30_return`, `hit_status` fields joined from price_track.

### 3.2 Holding (`/api/v1/holding`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/holding/current` | Current holdings with weighted avg cost, unrealized P&L |
| GET | `/holding/history` | All trade records (paginated) |
| GET | `/holding/closed` | Closed positions with post-sell tracking |
| POST | `/holding` | Add buy/sell record |
| PUT | `/holding/{id}` | Update trade record |
| DELETE | `/holding/{id}` | Delete trade record |
| GET | `/holding/summary` | 4 stat cards: total market value, unrealized P&L, realized P&L, annualized return |

**Business logic** (in `services/holding.py`):
- On buy: calculate new weighted avg cost
- On sell: calculate realized P&L = (sell_price - avg_cost) * qty - fees
- Current holdings: aggregate by stock_code, compute net qty, avg cost, unrealized P&L using latest close price
- Closed: stocks where net qty = 0, continue tracking T+7/T+30

### 3.3 Dashboard (`/api/v1/dashboard`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/dashboard/stats` | 4 stat cards: total assets, today P&L, cumulative win rate, tracking count |
| GET | `/dashboard/strategy-winrate` | Strategy × T+N hit rate matrix |
| GET | `/dashboard/sector-heatmap` | Sector grouping by tags |
| GET | `/dashboard/monthly-trend` | Monthly P&L trend (12 months) |
| GET | `/dashboard/top-bottom` | Top/Bottom 10 performers |

### 3.4 Review Note (`/api/v1/review`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/review` | List notes (query: `ref_type`, `tag`, `page`, `size`) |
| GET | `/review/{id}` | Get single note |
| POST | `/review` | Create note |
| PUT | `/review/{id}` | Update note |
| DELETE | `/review/{id}` | Delete note |
| GET | `/review/tags` | Get distinct error_tags |

### 3.5 Data Sync (`/api/v1/sync`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/sync/price` | Manual trigger: sync today's prices for all active stocks |
| POST | `/sync/backfill/{stock_code}` | Backfill historical prices for a stock |
| GET | `/sync/status` | Last sync timestamp, next scheduled sync |

**AKShare integration** (`services/price_sync.py`):
- Use `ak.stock_zh_a_hist(symbol, period="daily", start_date, end_date)` for historical data
- Use `ak.stock_zh_a_spot_em()` for real-time quotes (optional)
- Write to price_track with UPSERT (INSERT OR REPLACE)

### 3.6 Settings (`/api/v1/settings`)

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/settings` | Get current settings |
| PUT | `/settings` | Update settings (fee_rate, sync_time, etc.) |
| POST | `/settings/backup` | Export SQLite file |
| POST | `/settings/restore` | Import SQLite file |

---

## 4. Backend Service Layer Detail

### 4.1 T+N Return Calculation (`utils/helpers.py`)

```python
def calc_tn_return(stock_code: str, add_date: str, add_price: float, n: int, session) -> float | None:
    """Get the Nth trading day's close price after add_date, compute return."""
    # Query price_track ordered by trade_date > add_date, skip to nth row
    # Return (close_price - add_price) / add_price * 100
    pass

def judge_hit(direction: str, return_rate: float | None) -> str:
    if return_rate is None:
        return "pending"
    if direction == "up":
        return "hit" if return_rate > 0 else "miss"
    if direction == "down":
        return "hit" if return_rate < 0 else "miss"
    if direction == "shock":
        return "hit" if abs(return_rate) < 3 else "miss"
    return "pending"
```

### 4.2 Holding Cost Calculation (`services/holding.py`)

```python
def get_current_holdings(session) -> list[dict]:
    """Aggregate all buy/sell records by stock_code.
    For each stock:
      - net_qty = sum(buy qty) - sum(sell qty)
      - weighted cost from buy records
      - realized P&L from sell records
      - unrealized P&L = (latest_price - avg_cost) * net_qty
    Only return stocks with net_qty > 0.
    """
    pass

def get_closed_positions(session) -> list[dict]:
    """Stocks fully sold out. Continue tracking T+7/T+30 after sell date.
    Determine 卖飞/卖对 by comparing sell_price to subsequent prices.
    """
    pass
```

### 4.3 Dashboard Analytics (`services/analytics.py`)

```python
def get_strategy_winrate(session) -> list[dict]:
    """Group by pool_type × T+N period, compute hit rate."""
    pass

def get_sector_heatmap(session) -> list[dict]:
    """Group stocks by first tag (sector), compute avg return."""
    pass

def get_monthly_trend(session) -> list[dict]:
    """Monthly realized + unrealized P&L for last 12 months."""
    pass
```

### 4.4 Scheduled Sync (`tasks/scheduler.py`)

Use APScheduler with BackgroundScheduler:
- Daily at 15:30 (after market close): sync all active stocks' prices
- On startup: sync any missing dates

```python
from apscheduler.schedulers.background import BackgroundScheduler

def start_scheduler():
    scheduler = BackgroundScheduler()
    scheduler.add_job(sync_all_prices, 'cron', hour=15, minute=30, day_of_week='mon-fri')
    scheduler.start()
```

---

## 5. Frontend Component Architecture

### 5.1 Routing

```javascript
const routes = [
  { path: '/', redirect: '/dashboard' },
  { path: '/dashboard', component: Dashboard },
  { path: '/pool', component: StockPool },
  { path: '/holding', component: Holding },
  { path: '/review', component: ReviewNote },
  { path: '/settings', component: Settings },
]
```

Bottom nav: Dashboard / StockPool / Holding / ReviewNote (4 items)

### 5.2 Key Components

**Dashboard.vue** (page)
- `StatCards` - 4 stat cards (total assets, today P&L, win rate, tracking count)
- `StrategyChart` - ECharts grouped bar chart (pool_type × T+N)
- `MonthlyTrend` - ECharts line chart
- `TopBottomRank` - Two mini-tables

**StockPool.vue** (page)
- Top: search input + "Add" button
- `el-tabs` with 3 tabs (leader/funnel/watch)
- `PoolTable` - el-table with columns: stock, add_date, add_price, current_price, T+1/3/7/30 returns (color-coded), hit status, confidence stars, actions
- `PoolForm` - el-dialog for create/edit
- `KLineChart` - ECharts candlestick overlay (modal)

**Holding.vue** (page)
- `StatCards` - 4 cards (market value, unrealized P&L, realized P&L, annualized)
- `el-tabs` with 3 tabs
  - Tab 1: `HoldingTable` - current positions with avg cost, P&L
  - Tab 2: `TradeHistory` - all trades timeline
  - Tab 3: `ClosedReview` - closed positions with post-sell tracking

**ReviewNote.vue** (page)
- Top: search + tag filter chips
- `Timeline` - date-grouped vertical timeline
- `NoteCard` - each card: date, stock tags, title, error tags, content preview
- `NoteEditor` - el-dialog with markdown editor (use `md-editor-v3` or simple textarea)
- Floating action button (bottom-right)

### 5.3 Design Tokens (CSS Variables)

```css
:root {
  --primary: #1E40AF;
  --primary-light: #3B82F6;
  --profit: #10B981;
  --loss: #EF4444;
  --bg: #F8FAFC;
  --card-bg: #FFFFFF;
  --card-border: #E2E8F0;
  --header-bg: #F1F5F9;
  --text: #1E293B;
  --text-secondary: #64748B;
  --radius: 4px;
}
```

Element Plus theme override in `vite.config.js` to set primary color.

### 5.4 API Layer

Each API module (`api/stockPool.js`, etc.) exports functions wrapping axios calls:

```javascript
// api/stockPool.js
import request from './request'

export const getPoolList = (params) => request.get('/pool', { params })
export const createPool = (data) => request.post('/pool', data)
export const updatePool = (id, data) => request.put(`/pool/${id}`, data)
export const deletePool = (id) => request.delete(`/pool/${id}`)
```

---

## 6. Docker Setup

### docker-compose.yml

```yaml
version: '3.8'
services:
  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./backend:/app
    env_file: .env
    environment:
      - DATABASE_URL=sqlite:///./data/stockreview.db
    restart: unless-stopped

  frontend:
    build: ./frontend
    ports:
      - "3000:3000"
    volumes:
      - ./frontend:/app
      - /app/node_modules
    depends_on:
      - backend
    restart: unless-stopped

  nginx:
    image: nginx:alpine
    ports:
      - "80:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf
    depends_on:
      - frontend
      - backend
    restart: unless-stopped
```

### backend/Dockerfile

```dockerfile
FROM python:3.11-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
```

### frontend/Dockerfile

```dockerfile
FROM node:20-alpine
WORKDIR /app
COPY package.json .
RUN npm install
COPY . .
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
```

### nginx.conf

```nginx
server {
    listen 80;
    location / {
        proxy_pass http://frontend:3000;
    }
    location /api/ {
        proxy_pass http://backend:8000;
    }
}
```

---

## 7. Implementation Phases

### Phase 1: Foundation (Day 1-2)
1. Initialize project structure (backend + frontend scaffolding)
2. Setup SQLAlchemy models + Alembic migration (4 tables)
3. Create FastAPI app skeleton with CORS, database dependency
4. Create Vue3 project with Vite, install Element Plus + ECharts + Vue Router + Pinia
5. Setup Docker (backend, frontend, docker-compose)
6. Implement `AppLayout` + `BottomNav` + router

### Phase 2: Stock Pool Module (Day 3-4)
1. Backend: CRUD endpoints for stock_pool
2. Backend: T+N calculation + hit judgment logic
3. Backend: price_track model + basic sync endpoint
4. Frontend: `StockPool.vue` with 3 tabs
5. Frontend: `PoolTable` with T+N columns, color-coded returns
6. Frontend: `PoolForm` dialog for create/edit
7. Frontend: `KLineChart` modal

### Phase 3: Data Sync (Day 5)
1. AKShare integration: `price_sync.py` service
2. Historical backfill endpoint
3. APScheduler: daily auto-sync at 15:30
4. Frontend: sync status indicator

### Phase 4: Holding Module (Day 6-7)
1. Backend: CRUD for holding records
2. Backend: weighted avg cost calculation
3. Backend: current holdings aggregation with unrealized P&L
4. Backend: realized P&L calculation on sell
5. Backend: closed position tracking (卖飞/卖对)
6. Frontend: `Holding.vue` with 3 tabs
7. Frontend: `HoldingTable`, `TradeHistory`, `ClosedReview`
8. Frontend: 4 stat cards

### Phase 5: Dashboard (Day 8)
1. Backend: analytics service (strategy winrate, sector heatmap, monthly trend, top/bottom)
2. Frontend: `Dashboard.vue` with stat cards
3. Frontend: ECharts strategy winrate bar chart
4. Frontend: monthly trend line chart
5. Frontend: top/bottom ranking tables

### Phase 6: Review Notes (Day 9)
1. Backend: CRUD for review_note
2. Backend: tag aggregation endpoint
3. Frontend: `ReviewNote.vue` timeline view
4. Frontend: `NoteEditor` with markdown support
5. Frontend: tag filter chips

### Phase 7: Polish & Deploy (Day 10)
1. Settings page (backup/restore, fee config)
2. Mobile responsive testing and fixes
3. Docker Compose full-stack testing
4. Error handling, loading states, empty states
5. Seed data insertion script

---

## 8. Testing Strategy

### Backend Tests (pytest)

```
tests/
├── conftest.py           # Test DB fixture (in-memory SQLite)
├── test_models.py        # Model creation, constraints
├── test_stock_pool.py    # CRUD, T+N calc, hit judgment
├── test_holding.py       # Cost calc, P&L aggregation
├── test_analytics.py     # Dashboard aggregation queries
└── test_price_sync.py    # AKShare mock integration
```

- **conftest.py**: Create test client with in-memory SQLite, override DB dependency
- **Unit tests**: Test `utils/helpers.py` functions (T+N, hit judgment) in isolation
- **Integration tests**: Test API endpoints with test DB, verify response schemas
- **Mock AKShare**: Use `unittest.mock.patch` for `ak.stock_zh_a_hist` in sync tests

### Frontend Tests (Vitest)

- Component tests for `StatCard`, `PoolTable`, `HoldingTable` (mount + assert rendering)
- Composable tests for `useStockPool`, `useHolding` (mock API, test state management)

### Manual Testing Checklist
- Add stocks to all 3 pool types, verify T+N calculations
- Buy same stock multiple times, verify weighted avg cost
- Sell partial position, verify realized P&L
- Sell all, verify closed tracking (卖飞/卖对)
- Dashboard charts render with data
- Review notes CRUD + tag filtering
- Mobile viewport: all pages scrollable, buttons tappable

---

## 9. Key Dependencies

### backend/requirements.txt
```
fastapi==0.115.0
uvicorn[standard]==0.30.0
sqlalchemy==2.0.35
alembic==1.13.0
akshare>=1.14.0
pydantic==2.9.0
python-dotenv==1.0.0
apscheduler==3.10.0
pytest==8.3.0
httpx==0.27.0
```

### frontend/package.json (key deps)
```json
{
  "dependencies": {
    "vue": "^3.4.0",
    "vue-router": "^4.3.0",
    "pinia": "^2.2.0",
    "element-plus": "^2.8.0",
    "echarts": "^5.5.0",
    "axios": "^1.7.0",
    "md-editor-v3": "^5.0.0",
    "dayjs": "^1.11.0"
  },
  "devDependencies": {
    "vite": "^5.4.0",
    "@vitejs/plugin-vue": "^5.1.0",
    "vitest": "^2.0.0"
  }
}
```

---

## 10. Design Decisions & Tradeoffs

| Decision | Choice | Rationale |
|----------|--------|-----------|
| ORM | SQLAlchemy 2.0 | Async support if needed later, mature ecosystem |
| Migration | Alembic | Standard with SQLAlchemy, version-controlled schema |
| Scheduler | APScheduler | Lightweight, in-process, no Redis dependency |
| State mgmt | Pinia | Official Vue3 store, simpler than Vuex |
| Charts | ECharts | Rich financial chart support (candlestick, heatmap) |
| Markdown | md-editor-v3 | Vue3 native, lightweight, sufficient for notes |
| SQLite | File-based | Single-machine deployment, easy backup (copy file) |
| Auth | None | Personal single-user system, no auth needed |
| Real-time quotes | Not needed | Daily close price tracking is sufficient for review system |

---

## 11. Environment Variables (.env)

```env
DATABASE_URL=sqlite:///./data/stockreview.db
SYNC_HOUR=15
SYNC_MINUTE=30
DEFAULT_FEE_RATE=0.0003
CORS_ORIGINS=http://localhost:3000,http://localhost:5173
```
