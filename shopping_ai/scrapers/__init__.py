"""Scraper registry: maps store scraper_class name → scraper class."""

from __future__ import annotations

from shopping_ai.scrapers.amazon import AmazonScraper
from shopping_ai.scrapers.aliexpress import AliExpressScraper
from shopping_ai.scrapers.bjs import BJsScraper
from shopping_ai.scrapers.jet import JetScraper
from shopping_ai.scrapers.newegg import NewEggScraper
from shopping_ai.scrapers.overstock import OverstockScraper
from shopping_ai.scrapers.target import TargetScraper
from shopping_ai.scrapers.walmart import WalmartScraper
from shopping_ai.scrapers.zappos import ZapposScraper

SCRAPER_REGISTRY = {
    "amazon": AmazonScraper,
    "aliexpress": AliExpressScraper,
    "bjs": BJsScraper,
    "jet": JetScraper,
    "newegg": NewEggScraper,
    "overstock": OverstockScraper,
    "target": TargetScraper,
    "walmart": WalmartScraper,
    "zappos": ZapposScraper,
}

__all__ = ["SCRAPER_REGISTRY"]
