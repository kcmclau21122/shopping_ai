"""Overstock price scraper."""

from __future__ import annotations

import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class OverstockScraper(AbstractScraper):
    store_name = "overstock"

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

            meta = soup.find("meta", {"property": "og:price:amount"})
            if meta and meta.get("content"):
                price = self._parse_price(meta["content"])
                return ScrapeResult(
                    item_id=store_item.item_id,
                    store_id=store_item.store_id,
                    price=price,
                    unit_size=store_item.unit_size,
                    url=url,
                )

            for selector in [".product-price", ".price", "[itemprop='price']"]:
                el = soup.select_one(selector)
                if el:
                    text = el.get("content") or el.get_text(strip=True)
                    if text:
                        price = self._parse_price(text)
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
            logger.warning("Overstock scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
