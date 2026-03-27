"""BJs Wholesale Club price scraper."""

from __future__ import annotations

import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class BJsScraper(AbstractScraper):
    store_name = "bjs"

    def scrape_item(self, store_item: StoreItem) -> ScrapeResult:
        url = store_item.url or ""
        if not url:
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error="No URL configured",
            )
        try:
            soup = self._get_soup(url)

            # BJs price selectors
            for selector in [
                ".price-value",
                ".product-price .selling-price",
                "[data-automation='product-price']",
            ]:
                el = soup.select_one(selector)
                if el and el.get_text(strip=True):
                    price = self._parse_price(el.get_text(strip=True))
                    in_stock = soup.select_one(".out-of-stock") is None
                    return ScrapeResult(
                        item_id=store_item.item_id,
                        store_id=store_item.store_id,
                        price=price,
                        unit_size=store_item.unit_size,
                        url=url,
                        in_stock=in_stock,
                    )

            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error="Could not parse price",
            )
        except Exception as exc:
            logger.warning("BJs scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
