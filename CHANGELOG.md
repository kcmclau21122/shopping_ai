# Changelog

All notable changes to this project are documented here.

Format: `MAJOR.MINOR.PATCH`
- **MAJOR**: Incompatible API or schema changes
- **MINOR**: New features or enhancements (backwards compatible)
- **PATCH**: Bug fixes

---

## [1.0.0] — 2026-03-27

### Initial Release

**Core Features**
- PostgreSQL database backend with 6 tables: `stores`, `items`, `store_items`, `price_history`, `shopping_lists`, `shopping_list_items`
- Alembic migrations: schema creation (0001) + seed data for 13 stores (0002)
- Per-unit cost stored and indexed for fast optimizer queries
- Price history auto-appended via SQLAlchemy event hooks on every `store_items` update

**Store Management**
- Add/remove/deactivate stores (online and local)
- 13 pre-seeded stores: Amazon (Prime), BJs, Walmart, Trader Joes, Weis, Sprouts, Green Valley, Jet.com, AliExpress, Zappos, NewEgg, Overstock, Target

**Item Management**
- Add/remove/search items with unit types: lb, oz, fl_oz, count, kg, g, ml, liter, pair, pack, box, bag, roll, sheet, gallon
- Optional brand, category, UPC fields

**Price Tracking**
- Record/update prices with per-unit cost auto-computed
- Per-item shipping cost override support
- Price history view with configurable date range
- Side-by-side store comparison with Rich table output

**Shopping Optimizer**
- Greedy strategy (default): weighted set-cover, runs instantly for any list size
- ILP strategy (optional, `--strategy ilp`): exact solution via PuLP + CBC solver
- Amazon Prime awareness: Prime-eligible items get $0 shipping; non-Prime items charged per item
- Online store free-shipping threshold support
- `--max-stores` hard cap, `--no-online`, `--prefer-local` flags
- Export to CSV or JSON (`--export csv|json`)

**Daily Price Updater**
- `update_prices.py` standalone script for Windows Task Scheduler
- Per-store scrapers: Amazon, Walmart, Target, BJs, NewEgg, Overstock, Zappos, AliExpress
- Manual-entry stubs for local stores without public scraping APIs (Trader Joes, Weis, Sprouts, Green Valley)
- Jet.com noted as shut down (2020); stub returns informational message
- Rotating log file (`logs/price_update.log`, 5MB × 7 backups)

**Infrastructure**
- Docker Compose with correct `POSTGRES_PASSWORD` env var (fixes initialization error)
- `python-dotenv` `.env` loading for all secrets
- `pyproject.toml` with `shopping-ai` CLI entry point
