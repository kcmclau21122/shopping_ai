"""Jet.com price scraper (note: Jet.com merged into Walmart in 2020; stub for legacy data)."""

from __future__ import annotations

import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class JetScraper(AbstractScraper):
    store_name = "jet"

    def scrape_item(self, store_item: StoreItem) -> ScrapeResult:
        """Jet.com was acquired by Walmart and shut down in 2020.
        This scraper returns a manual-entry-required result."""
        logger.warning(
            "Jet.com shut down in 2020. Store item id=%d requires manual price entry.",
            store_item.id,
        )
        return ScrapeResult(
            item_id=store_item.item_id,
            store_id=store_item.store_id,
            price=store_item.price,
            unit_size=store_item.unit_size,
            url=store_item.url or "",
            error="Jet.com is no longer operational (shut down 2020). Please update manually or remove this store.",
        )
