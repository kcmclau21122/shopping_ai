"""Walmart price scraper."""

from __future__ import annotations

import json
import logging
import re

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class WalmartScraper(AbstractScraper):
    store_name = "walmart"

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

            # Walmart embeds product data as JSON in a script tag
            script = soup.find("script", {"id": "__NEXT_DATA__"})
            if script:
                data = json.loads(script.string)
                try:
                    product = data["props"]["pageProps"]["initialData"]["data"]["product"]
                    price_info = product["priceInfo"]["currentPrice"]
                    price = self._parse_price(str(price_info["price"]))
                    in_stock = product.get("availabilityStatus", "").lower() == "in_stock"
                    return ScrapeResult(
                        item_id=store_item.item_id,
                        store_id=store_item.store_id,
                        price=price,
                        unit_size=store_item.unit_size,
                        url=url,
                        in_stock=in_stock,
                    )
                except (KeyError, TypeError):
                    pass

            # Fallback: CSS selector
            el = soup.select_one("[itemprop='price'], .price-characteristic")
            if el:
                price = self._parse_price(el.get("content") or el.get_text(strip=True))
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
            logger.warning("Walmart scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
