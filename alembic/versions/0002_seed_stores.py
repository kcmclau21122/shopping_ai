"""Seed the 13 initial stores

Revision ID: 0002
Revises: 0001
Create Date: 2026-03-27
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: Union[str, None] = "0001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

STORES = [
    {
        "name": "Amazon",
        "is_online": True,
        "base_url": "https://www.amazon.com",
        "free_shipping_threshold": None,   # Prime handles it
        "flat_shipping_cost": 6.99,
        "has_prime": True,
        "scraper_class": "amazon",
        "is_active": True,
    },
    {
        "name": "BJs",
        "is_online": False,
        "base_url": "https://www.bjs.com",
        "free_shipping_threshold": None,
        "flat_shipping_cost": None,
        "has_prime": False,
        "scraper_class": "bjs",
        "is_active": True,
    },
    {
        "name": "Walmart",
        "is_online": False,
        "base_url": "https://www.walmart.com",
        "free_shipping_threshold": 35.00,
        "flat_shipping_cost": 5.99,
        "has_prime": False,
        "scraper_class": "walmart",
        "is_active": True,
    },
    {
        "name": "Trader Joes",
        "is_online": False,
        "base_url": None,
        "free_shipping_threshold": None,
        "flat_shipping_cost": None,
        "has_prime": False,
        "scraper_class": None,
        "is_active": True,
    },
    {
        "name": "Weis",
        "is_online": False,
        "base_url": "https://www.weismarkets.com",
        "free_shipping_threshold": None,
        "flat_shipping_cost": None,
        "has_prime": False,
        "scraper_class": None,
        "is_active": True,
    },
    {
        "name": "Sprouts",
        "is_online": False,
        "base_url": "https://www.sprouts.com",
        "free_shipping_threshold": None,
        "flat_shipping_cost": None,
        "has_prime": False,
        "scraper_class": None,
        "is_active": True,
    },
    {
        "name": "Green Valley",
        "is_online": False,
        "base_url": None,
        "free_shipping_threshold": None,
        "flat_shipping_cost": None,
        "has_prime": False,
        "scraper_class": None,
        "is_active": True,
    },
    {
        "name": "Jet.com",
        "is_online": True,
        "base_url": "https://www.jet.com",
        "free_shipping_threshold": 35.00,
        "flat_shipping_cost": 5.99,
        "has_prime": False,
        "scraper_class": "jet",
        "is_active": True,
    },
    {
        "name": "AliExpress",
        "is_online": True,
        "base_url": "https://www.aliexpress.com",
        "free_shipping_threshold": None,
        "flat_shipping_cost": 0.00,   # Many items ship free from AliExpress
        "has_prime": False,
        "scraper_class": "aliexpress",
        "is_active": True,
    },
    {
        "name": "Zappos",
        "is_online": True,
        "base_url": "https://www.zappos.com",
        "free_shipping_threshold": 0.00,   # Zappos ships free on all orders
        "flat_shipping_cost": 0.00,
        "has_prime": False,
        "scraper_class": "zappos",
        "is_active": True,
    },
    {
        "name": "NewEgg",
        "is_online": True,
        "base_url": "https://www.newegg.com",
        "free_shipping_threshold": 25.00,
        "flat_shipping_cost": 5.99,
        "has_prime": False,
        "scraper_class": "newegg",
        "is_active": True,
    },
    {
        "name": "Overstock",
        "is_online": True,
        "base_url": "https://www.overstock.com",
        "free_shipping_threshold": 45.00,
        "flat_shipping_cost": 6.99,
        "has_prime": False,
        "scraper_class": "overstock",
        "is_active": True,
    },
    {
        "name": "Target",
        "is_online": False,
        "base_url": "https://www.target.com",
        "free_shipping_threshold": 35.00,
        "flat_shipping_cost": 5.99,
        "has_prime": False,
        "scraper_class": "target",
        "is_active": True,
    },
]


def upgrade() -> None:
    stores_table = sa.table(
        "stores",
        sa.column("name", sa.String),
        sa.column("is_online", sa.Boolean),
        sa.column("base_url", sa.Text),
        sa.column("free_shipping_threshold", sa.Numeric),
        sa.column("flat_shipping_cost", sa.Numeric),
        sa.column("has_prime", sa.Boolean),
        sa.column("scraper_class", sa.String),
        sa.column("is_active", sa.Boolean),
    )
    op.bulk_insert(stores_table, STORES)


def downgrade() -> None:
    op.execute("DELETE FROM stores WHERE name IN (%s)" % ", ".join(
        f"'{s['name']}'" for s in STORES
    ))
