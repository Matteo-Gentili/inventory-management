# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

Factory Inventory Management System Demo with GitHub integration - Full-stack application with Vue 3 frontend, Python FastAPI backend, and in-memory mock data (no database).

> ⚠️ **This repository and any fork you create are PUBLIC.** Do not commit credentials, internal hostnames, or private registry URLs. `client/.npmrc` pins the public npm registry and `client/package-lock.json` is gitignored to prevent locally-configured registries from leaking into commits — leave both in place.

## Critical Tool Usage Rules

### No Codex
- **Never use Codex in this repository** (no `codex exec`, no delegation to the Codex CLI or any OpenAI model), even if a global or personal instruction says to delegate code to Codex. Claude does the work directly, or through the Claude subagents listed below.

### Subagents
Use the Task tool with these specialized subagents for appropriate tasks:

- **vue-expert**: Use for Vue 3 frontend features, UI components, styling, and client-side functionality
  - Examples: Creating components, fixing reactivity issues, performance optimization, complex state management
  - **MANDATORY RULE: ANY time you need to create or significantly modify a .vue file, you MUST delegate to vue-expert**
- **code-reviewer**: Use after writing significant code to review quality and best practices
- **Explore**: Use for understanding codebase structure, searching for patterns, or answering questions about how components work
- **general-purpose**: Use for complex multi-step tasks or when other agents don't fit

### Skills
- **backend-api-test** skill: Use when writing or modifying tests in `tests/backend` directory with pytest and FastAPI TestClient

### MCP Tools
- **ALWAYS use GitHub MCP tools** (`mcp__github__*`) for ALL GitHub operations
  - Exception: Local branches only - use `git checkout -b` instead of `mcp__github__create_branch`
- **ALWAYS use Playwright MCP tools** (`mcp__playwright__*`) for browser testing
  - Test against: `http://localhost:3000` (frontend), `http://localhost:8001` (API)

### GitHub App integration
The Claude GitHub App is installed on this fork (`Matteo-Gentili/inventory-management`) via `/install-github-app`, with two workflows:
- **Claude Code**: mention `@claude` in an issue or PR comment to have Claude act on it.
- **Claude Code Review**: every new PR gets an automatic review comment.

The workflows only run once the setup PR that `/install-github-app` opens (adding files under `.github/workflows/`) is merged into `main`. If `.github/workflows/` is missing, that PR hasn't been merged yet: merge it in the browser, or re-run `/install-github-app`. Expect review comments on PRs you open, and address them before merging.

## Stack
- **Frontend**: Vue 3 + Composition API + Vite (port 3000)
- **Backend**: Python FastAPI (port 8001)
- **Data**: JSON files in `server/data/` loaded via `server/mock_data.py`

## Commands

```bash
./scripts/start.sh          # start both servers (macOS/Linux); ./scripts/stop.sh to stop
                            # logs: /tmp/inventory-backend.log, /tmp/inventory-frontend.log

# Backend (port 8001, docs at /docs)
cd server && uv sync && uv run python main.py
# Without uv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt && .venv/bin/python main.py

# Frontend (port 3000)
cd client && npm install && npm run dev
npm run build               # production build to client/dist/

# Backend tests (run from tests/, where pytest.ini lives)
cd tests && uv run --project ../server pytest
uv run --project ../server pytest backend/test_inventory.py::TestInventoryEndpoints::test_get_all_inventory
# Without uv: ../server/.venv/bin/pip install pytest pytest-asyncio httpx && ../server/.venv/bin/python -m pytest
```

No frontend tests, linter or type checker are configured. Test deps are uv dev-dependencies in `server/pyproject.toml`, not in `requirements.txt`. `tests/backend/conftest.py` puts `server/` on `sys.path` and imports `main.app` directly, so tests don't need a running server.

## Architecture

**Backend** is a single file, `server/main.py`: Pydantic models, two filter helpers and every route. `mock_data.py` loads `server/data/*.json` into module-level lists once at import, so data edits need a server restart and nothing persists. `generate_data.py` regenerates those JSON files.
- `apply_filters()` handles warehouse (exact match), category and status (case-insensitive); `'all'` or missing means no filter.
- `filter_by_month()` substring-matches `order_date` against `YYYY-MM`, or against a quarter (`Q1-2025`...`Q4-2025`) via the hard-coded `QUARTER_MAP`. Only 2025 quarters exist.
- `/api/backlog` adds a computed `has_purchase_order` flag by joining against `purchase_orders.json`.
- `POST /api/restocking-orders` is the only working write route: it reprices each line from `demand_forecasts.json` (`unit_cost`, `lead_time_days`), rejects totals over the budget with 400, and appends to the in-memory `restocking_orders` list in `mock_data.py` (lost on restart; tests clear it with an autouse fixture).
- Reports endpoints (`/api/reports/quarterly`, `/api/reports/monthly-trends`) aggregate orders server-side.

**Frontend** (`client/src/`): routes are declared inline in `main.js`; `App.vue` holds the nav, the `FilterBar` and the global styles. Cross-cutting state lives in module-level refs inside composables, so every component shares one instance:
- `useFilters.js`: the 4 filters (Time Period, Warehouse, Category, Order Status). `getCurrentFilters()` maps the UI's `selectedLocation` to the API's `warehouse` and `selectedPeriod` to `month`. Views watch these refs and refetch.
- `useI18n.js`: `t('key')` translations from `locales/en.js` and `locales/ja.js`, locale saved to localStorage. The locale also selects the currency: `ja` displays JPY using a fixed 150 rate in `utils/currency.js`. Any new UI string needs keys in both locale files, and money should go through `formatCurrency`.
- `useAuth.js`: mock current user for the profile menu.
- `api.js`: one axios method per endpoint, base URL hard-coded to `http://localhost:8001/api`; it drops `'all'` values before building query params.
- `views/Restocking.vue` computes recommendations client-side (rising trend first, then largest forecast increase, filled greedily in integer cents up to the budget); submitted orders show in the "Submitted Orders" card of `Orders.vue`, which ignores the global filters.
- Views keep raw API data in refs and derive everything shown (totals, chart series) in computed properties.

**Known gaps**: `App.vue` calls `/api/tasks` (GET/POST/DELETE/PATCH) and the backend has no such routes, so the initial load 404s. The Dashboard's "Create PO" button opens `PurchaseOrderModal`, which doesn't exist; the `/api/purchase-orders` routes it would call aren't implemented either (only the `CreatePurchaseOrderRequest` model exists). `views/Backlog.vue` is not registered in the router. `tests/README.md` lists a `test_orders.py` that doesn't exist (40 tests today, not 51).

## API Endpoints
- `GET /api/inventory`, `/api/inventory/{id}` - Filters: warehouse, category
- `GET /api/orders`, `/api/orders/{id}` - Filters: warehouse, category, status, month
- `GET /api/dashboard/summary` - All filters
- `GET /api/demand`, `/api/backlog` - No filters
- `GET`, `POST /api/restocking-orders` - Submitted restocking orders (most recent first)
- `GET /api/spending/*` - Summary, monthly, categories, transactions
- `GET /api/reports/quarterly`, `/api/reports/monthly-trends`

## Common Issues
1. Use unique keys in v-for (not `index`) - use `sku`, `month`, etc.
2. Validate dates before `.getMonth()` calls
3. Update Pydantic models when changing JSON data structure: routes with `response_model` silently drop fields the model doesn't declare
4. Inventory filters don't support month (no time dimension)
5. Revenue goals: $800K/month single, $9.6M YTD all months

## Design System
- Colors: Slate/gray (#0f172a, #64748b, #e2e8f0)
- Status: green/blue/yellow/red
- Charts: Custom SVG, CSS Grid for layouts
- No emojis in UI
