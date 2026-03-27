"""Initial schema: stores, items, store_items, price_history, shopping_lists, shopping_list_items

Revision ID: 0001
Revises:
Create Date: 2026-03-27
"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create unit_type enum
    unit_type_enum = sa.Enum(
        "lb", "oz", "fl_oz", "count", "kg", "g", "ml", "liter",
        "pair", "pack", "box", "bag", "roll", "sheet", "gallon",
        name="unit_type",
    )
    unit_type_enum.create(op.get_bind(), checkfirst=True)

    op.create_table(
        "stores",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("is_online", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("base_url", sa.Text(), nullable=True),
        sa.Column("free_shipping_threshold", sa.Numeric(10, 2), nullable=True),
        sa.Column("flat_shipping_cost", sa.Numeric(10, 2), nullable=True),
        sa.Column("has_prime", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("scraper_class", sa.String(120), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name"),
    )

    op.create_table(
        "items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("brand", sa.String(120), nullable=True),
        sa.Column("category", sa.String(100), nullable=True),
        sa.Column("unit_type", sa.Enum(
            "lb", "oz", "fl_oz", "count", "kg", "g", "ml", "liter",
            "pair", "pack", "box", "bag", "roll", "sheet", "gallon",
            name="unit_type", create_type=False,
        ), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("upc", sa.String(20), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "store_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("store_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(10, 4), nullable=False),
        sa.Column("unit_size", sa.Numeric(10, 4), nullable=False),
        sa.Column("per_unit_cost", sa.Numeric(10, 6), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("in_stock", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("is_prime_eligible", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("shipping_cost_override", sa.Numeric(10, 2), nullable=True),
        sa.Column("last_updated", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["store_id"], ["stores.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("store_id", "item_id"),
    )
    op.create_index("idx_store_items_item_id", "store_items", ["item_id"])
    op.create_index("idx_store_items_store_id", "store_items", ["store_id"])
    op.create_index("idx_store_items_per_unit", "store_items", ["per_unit_cost"])

    op.create_table(
        "price_history",
        sa.Column("id", sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column("store_item_id", sa.Integer(), nullable=False),
        sa.Column("price", sa.Numeric(10, 4), nullable=False),
        sa.Column("unit_size", sa.Numeric(10, 4), nullable=False),
        sa.Column("per_unit_cost", sa.Numeric(10, 6), nullable=False),
        sa.Column("in_stock", sa.Boolean(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(["store_item_id"], ["store_items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "idx_price_history_store_item", "price_history",
        ["store_item_id", "recorded_at"],
    )

    op.create_table(
        "shopping_lists",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "shopping_list_items",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("shopping_list_id", sa.Integer(), nullable=False),
        sa.Column("item_id", sa.Integer(), nullable=False),
        sa.Column("quantity", sa.Numeric(10, 4), nullable=False, server_default="1"),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["shopping_list_id"], ["shopping_lists.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["item_id"], ["items.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("shopping_list_id", "item_id"),
    )


def downgrade() -> None:
    op.drop_table("shopping_list_items")
    op.drop_table("shopping_lists")
    op.drop_index("idx_price_history_store_item", table_name="price_history")
    op.drop_table("price_history")
    op.drop_index("idx_store_items_per_unit", table_name="store_items")
    op.drop_index("idx_store_items_store_id", table_name="store_items")
    op.drop_index("idx_store_items_item_id", table_name="store_items")
    op.drop_table("store_items")
    op.drop_table("items")
    op.drop_table("stores")
    sa.Enum(name="unit_type").drop(op.get_bind(), checkfirst=True)
