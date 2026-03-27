"""Zappos price scraper."""

from __future__ import annotations

import json
import logging

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class ZapposScraper(AbstractScraper):
    store_name = "zappos"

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

            # Zappos LD+JSON
            for script in soup.find_all("script", {"type": "application/ld+json"}):
                try:
                    data = json.loads(script.string)
                    if isinstance(data, dict) and data.get("@type") == "Product":
                        offers = data.get("offers", {})
                        price_val = offers.get("price") or offers.get("lowPrice")
                        if price_val:
                            price = self._parse_price(str(price_val))
                            return ScrapeResult(
                                item_id=store_item.item_id,
                                store_id=store_item.store_id,
                                price=price,
                                unit_size=store_item.unit_size,
                                url=url,
                            )
                except (json.JSONDecodeError, TypeError):
                    continue

            # Fallback selector
            el = soup.select_one(".price, #price, [itemprop='price']")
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
            logger.warning("Zappos scrape failed url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
