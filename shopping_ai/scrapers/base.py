"""Abstract base scraper and shared HTTP helpers."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from decimal import Decimal

import requests
from bs4 import BeautifulSoup
from sqlalchemy import select
from sqlalchemy.orm import Session
from tenacity import retry, stop_after_attempt, wait_exponential

from shopping_ai.config import Settings
from shopping_ai.db.models import StoreItem

logger = logging.getLogger(__name__)


@dataclass
class ScrapeResult:
    item_id: int
    store_id: int
    price: Decimal
    unit_size: Decimal
    url: str
    in_stock: bool = True
    is_prime_eligible: bool = False
    error: str | None = None

    @property
    def success(self) -> bool:
        return self.error is None


class AbstractScraper(ABC):
    """Base class for all store scrapers."""

    #: Must match the value in stores.scraper_class
    store_name: str = ""

    def __init__(self, session: Session, settings: Settings) -> None:
        self.session = session
        self.settings = settings
        self._http = requests.Session()
        self._http.headers.update({"User-Agent": settings.user_agent})

    @abstractmethod
    def scrape_item(self, store_item: StoreItem) -> ScrapeResult:
        """Scrape current price for a single StoreItem. Must not raise."""
        ...

    def scrape_all(self) -> list[ScrapeResult]:
        """Scrape all StoreItems linked to this store."""
        from shopping_ai.db.models import Store

        store = self.session.scalar(
            select(Store).where(Store.scraper_class == self.store_name)
        )
        if store is None:
            logger.warning("No active store with scraper_class=%r", self.store_name)
            return []

        store_items = list(
            self.session.scalars(
                select(StoreItem).where(
                    StoreItem.store_id == store.id,
                    StoreItem.url.is_not(None),
                )
            )
        )
        results: list[ScrapeResult] = []
        for si in store_items:
            try:
                result = self.scrape_item(si)
            except Exception as exc:
                logger.exception("Unexpected error scraping store_item id=%d: %s", si.id, exc)
                result = ScrapeResult(
                    item_id=si.item_id,
                    store_id=si.store_id,
                    price=si.price,
                    unit_size=si.unit_size,
                    url=si.url or "",
                    error=str(exc),
                )
            results.append(result)
            time.sleep(1)  # polite crawl delay
        return results

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    def _get_soup(self, url: str) -> BeautifulSoup:
        """Fetch a URL and return parsed BeautifulSoup. Retries on failure."""
        response = self._http.get(url, timeout=self.settings.request_timeout)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")

    def _parse_price(self, text: str) -> Decimal:
        """Strip currency symbols and parse to Decimal."""
        cleaned = text.strip().replace("$", "").replace(",", "").strip()
        return Decimal(cleaned)
