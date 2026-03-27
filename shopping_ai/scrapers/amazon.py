"""Amazon price scraper."""

from __future__ import annotations

import logging
from decimal import Decimal

from shopping_ai.db.models import StoreItem
from shopping_ai.scrapers.base import AbstractScraper, ScrapeResult

logger = logging.getLogger(__name__)


class AmazonScraper(AbstractScraper):
    store_name = "amazon"

    def scrape_item(self, store_item: StoreItem) -> ScrapeResult:
        url = store_item.url or ""
        if not url:
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error="No URL configured for this item",
            )

        try:
            soup = self._get_soup(url)

            # Price: try multiple selectors Amazon uses
            price_text = None
            for selector in [
                "#priceblock_ourprice",
                "#priceblock_dealprice",
                ".a-price .a-offscreen",
                "#price_inside_buybox",
                "#apex_offerDisplay_desktop .a-price .a-offscreen",
            ]:
                el = soup.select_one(selector)
                if el and el.get_text(strip=True):
                    price_text = el.get_text(strip=True)
                    break

            if price_text is None:
                return ScrapeResult(
                    item_id=store_item.item_id,
                    store_id=store_item.store_id,
                    price=store_item.price,
                    unit_size=store_item.unit_size,
                    url=url,
                    error="Could not find price on page",
                )

            price = self._parse_price(price_text)

            # Out of stock check
            in_stock = True
            unavail = soup.select_one("#availability")
            if unavail and "unavailable" in unavail.get_text(strip=True).lower():
                in_stock = False

            # Prime badge
            is_prime = False
            prime_el = soup.select_one("#isPrimeBadge, .a-icon-prime, #prime-logo")
            if prime_el:
                is_prime = True

            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=price,
                unit_size=store_item.unit_size,
                url=url,
                in_stock=in_stock,
                is_prime_eligible=is_prime,
            )

        except Exception as exc:
            logger.warning("Amazon scrape failed for url=%s: %s", url, exc)
            return ScrapeResult(
                item_id=store_item.item_id,
                store_id=store_item.store_id,
                price=store_item.price,
                unit_size=store_item.unit_size,
                url=url,
                error=str(exc),
            )
