"""
Daily price updater — invoked by Windows Task Scheduler.

Usage:
    python update_prices.py
    python update_prices.py --store amazon
    python update_prices.py --log-file logs/price_update.log

Windows Task Scheduler setup:
    Program:   C:\\path\\to\\shopping_ai\\.venv\\Scripts\\python.exe
    Arguments: C:\\path\\to\\shopping_ai\\update_prices.py
    Start in:  C:\\path\\to\\shopping_ai
    Trigger:   Daily at 06:00
"""

from __future__ import annotations

import argparse
import logging
import logging.handlers
import sys
from pathlib import Path

# Ensure the project root is on sys.path regardless of cwd (required by Task Scheduler)
_PROJECT_ROOT = Path(__file__).parent.resolve()
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))


def setup_logging(log_file: str | None, log_level: str) -> None:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    if log_file:
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        handlers.append(
            logging.handlers.RotatingFileHandler(
                log_path,
                maxBytes=5 * 1024 * 1024,   # 5 MB
                backupCount=7,
                encoding="utf-8",
            )
        )
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)-8s %(name)s  %(message)s",
        handlers=handlers,
    )


def run_update(store_filter: str | None = None) -> int:
    """
    Run all scrapers (or one specific store).
    Returns exit code: 0 = all ok, 1 = partial failures, 2 = total failure.
    """
    from shopping_ai.config import get_settings
    from shopping_ai.db.connection import get_session
    from shopping_ai.db.models import Store
    from shopping_ai.prices.service import record_price
    from shopping_ai.scrapers import SCRAPER_REGISTRY
    from sqlalchemy import select

    logger = logging.getLogger(__name__)
    settings = get_settings()

    total = 0
    success = 0
    failed = 0

    with get_session() as session:
        stmt = select(Store).where(Store.is_active.is_(True), Store.scraper_class.is_not(None))
        if store_filter:
            stmt = stmt.where(Store.scraper_class == store_filter)
        stores = list(session.scalars(stmt))

        if not stores:
            logger.warning("No stores with scrapers found (filter=%r)", store_filter)
            return 2

        for store in stores:
            scraper_cls = SCRAPER_REGISTRY.get(store.scraper_class)
            if scraper_cls is None:
                logger.info("No scraper registered for '%s', skipping", store.scraper_class)
                continue

            logger.info("Scraping %s (%s)...", store.name, store.scraper_class)
            scraper = scraper_cls(session, settings)
            results = scraper.scrape_all()

            for result in results:
                total += 1
                if result.error:
                    failed += 1
                    logger.warning(
                        "  [%s] item_id=%d FAILED: %s",
                        store.name, result.item_id, result.error,
                    )
                    continue
                try:
                    record_price(
                        session,
                        store_id=result.store_id,
                        item_id=result.item_id,
                        price=result.price,
                        unit_size=result.unit_size,
                        url=result.url,
                        in_stock=result.in_stock,
                        is_prime_eligible=result.is_prime_eligible,
                    )
                    success += 1
                    logger.debug(
                        "  [%s] item_id=%d updated: $%s",
                        store.name, result.item_id, result.price,
                    )
                except Exception as exc:
                    failed += 1
                    logger.error(
                        "  [%s] item_id=%d DB write failed: %s",
                        store.name, result.item_id, exc,
                    )

    logger.info("Update complete: %d/%d succeeded, %d failed", success, total, failed)

    if total == 0:
        return 2
    if failed > 0 and success == 0:
        return 2
    if failed > 0:
        return 1
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Shopping AI daily price updater")
    parser.add_argument("--store", default=None, help="Only update this scraper class (e.g. amazon)")
    parser.add_argument("--log-file", default="logs/price_update.log", help="Log file path")
    parser.add_argument("--log-level", default=None, help="Override log level (DEBUG/INFO/WARNING)")
    args = parser.parse_args()

    from shopping_ai.config import get_settings
    settings = get_settings()
    log_level = args.log_level or settings.log_level
    setup_logging(args.log_file, log_level)

    logger = logging.getLogger(__name__)
    logger.info("=== Shopping AI price update started ===")

    exit_code = run_update(store_filter=args.store)

    logger.info("=== Shopping AI price update finished (exit=%d) ===", exit_code)
    sys.exit(exit_code)


if __name__ == "__main__":
    main()
