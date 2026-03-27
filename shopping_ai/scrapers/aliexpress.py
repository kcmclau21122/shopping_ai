"""AliExpress price scraper."""

from __future__ import annotations

import json
import logging
import re

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class AliExpressScraper(AbstractScraper):
    store_name = "aliexpress"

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

            # AliExpress embeds price in a JS variable
            for script in soup.find_all("script"):
                text = script.string or ""
                match = re.search(r'"minAmount"\s*:\s*\{"value"\s*:\s*([\d.]+)', text)
                if match:
                    price = self._parse_price(match.group(1))
                    return ScrapeResult(
                        item_id=store_item.item_id,
                        store_id=store_item.store_id,
                        price=price,
                        unit_size=store_item.unit_size,
                        url=url,
                    )

            # Fallback: selector
            el = soup.select_one(".product-price-value, .uniform-banner-box-price")
            if el:
                price = self._parse_price(el.get_text(strip=True))
                return ScrapeResult(
                    item_id=store_item.item_id,
                    store_id=store_item.store_id,
                    price=price,
                    unit_size=store_item.unit_size,
                    url=url,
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
            logger.warning("AliExpress scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
