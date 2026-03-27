"""Generic stub for local stores without web scrapers (manual price entry required)."""

from __future__ import annotations

import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class GenericLocalScraper(AbstractScraper):
    """Placeholder scraper for stores that require manual price entry
    (Trader Joes, Weis, Sprouts, Green Valley, etc.)."""

    store_name = "generic_local"

    def scrape_item(self, store_item: StoreItem) -> ScrapeResult:
        logger.info(
            "Store item id=%d requires manual price entry (no scraper available).",
            store_item.id,
        )
        return ScrapeResult(
            item_id=store_item.item_id,
            store_id=store_item.store_id,
            price=store_item.price,
            unit_size=store_item.unit_size,
            url=store_item.url or "",
            error="Manual entry required — use: shopping-ai price set",
        )
