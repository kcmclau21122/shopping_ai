"""Target price scraper."""

from __future__ import annotations

import json
import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class TargetScraper(AbstractScraper):
    store_name = "target"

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

            # Target uses __TGT_DATA__ JSON blob
            script = soup.find("script", {"id": "__TGT_DATA__"})
            if script:
                data = json.loads(script.string)
                try:
                    price = self._parse_price(
                        str(data["__PRELOADED_QUERIES__"]["queries"][0][1]
                            ["data"]["product"]["price"]["current_retail"])
                    )
                    return ScrapeResult(
                        item_id=store_item.item_id,
                        store_id=store_item.store_id,
                        price=price,
                        unit_size=store_item.unit_size,
                        url=url,
                    )
                except (KeyError, TypeError, IndexError):
                    pass

            # Fallback: meta tag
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

            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error="Could not parse price",
            )
        except Exception as exc:
            logger.warning("Target scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
