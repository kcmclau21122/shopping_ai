"""SQLAlchemy ORM models for shopping_ai."""

from __future__ import annotations

import enum
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    event,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class UnitType(str, enum.Enum):
    lb = "lb"
    oz = "oz"
    fl_oz = "fl_oz"
    count = "count"
    kg = "kg"
    g = "g"
    ml = "ml"
    liter = "liter"
    pair = "pair"
    pack = "pack"
    box = "box"
    bag = "bag"
    roll = "roll"
    sheet = "sheet"
    gallon = "gallon"


class Store(Base):
    __tablename__ = "stores"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False, unique=True)
    is_online: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    free_shipping_threshold: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    flat_shipping_cost: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    has_prime: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    scraper_class: Mapped[str | None] = mapped_column(String(120), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    store_items: Mapped[list[StoreItem]] = relationship(
        "StoreItem", back_populates="store", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        kind = "Online" if self.is_online else "Local"
        return f"<Store id={self.id} name={self.name!r} type={kind}>"


class Item(Base):
    __tablename__ = "items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    category: Mapped[str | None] = mapped_column(String(100), nullable=True)
    unit_type: Mapped[UnitType] = mapped_column(
        Enum(UnitType, name="unit_type"), nullable=False
    )
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    upc: Mapped[str | None] = mapped_column(String(20), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    store_items: Mapped[list[StoreItem]] = relationship(
        "StoreItem", back_populates="item", cascade="all, delete-orphan"
    )
    shopping_list_items: Mapped[list[ShoppingListItem]] = relationship(
        "ShoppingListItem", back_populates="item"
    )

    def __repr__(self) -> str:
        return f"<Item id={self.id} name={self.name!r} unit={self.unit_type}>"


class StoreItem(Base):
    """Tracks the current price of an item at a specific store."""

    __tablename__ = "store_items"
    __table_args__ = (UniqueConstraint("store_id", "item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    store_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("stores.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    unit_size: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    per_unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    url: Mapped[str | None] = mapped_column(Text, nullable=True)
    in_stock: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_prime_eligible: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    shipping_cost_override: Mapped[Decimal | None] = mapped_column(Numeric(10, 2), nullable=True)
    last_updated: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    store: Mapped[Store] = relationship("Store", back_populates="store_items")
    item: Mapped[Item] = relationship("Item", back_populates="store_items")
    price_history: Mapped[list[PriceHistory]] = relationship(
        "PriceHistory", back_populates="store_item", cascade="all, delete-orphan"
    )

    __table_args__ = (
        UniqueConstraint("store_id", "item_id"),
        Index("idx_store_items_item_id", "item_id"),
        Index("idx_store_items_store_id", "store_id"),
        Index("idx_store_items_per_unit", "per_unit_cost"),
    )

    def __repr__(self) -> str:
        return (
            f"<StoreItem store_id={self.store_id} item_id={self.item_id} "
            f"per_unit={self.per_unit_cost}>"
        )


class PriceHistory(Base):
    """Append-only price history log."""

    __tablename__ = "price_history"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    store_item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("store_items.id", ondelete="CASCADE"), nullable=False
    )
    price: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    unit_size: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False)
    per_unit_cost: Mapped[Decimal] = mapped_column(Numeric(10, 6), nullable=False)
    in_stock: Mapped[bool] = mapped_column(Boolean, nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    store_item: Mapped[StoreItem] = relationship("StoreItem", back_populates="price_history")

    __table_args__ = (
        Index("idx_price_history_store_item", "store_item_id", "recorded_at"),
    )


class ShoppingList(Base):
    __tablename__ = "shopping_lists"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    items: Mapped[list[ShoppingListItem]] = relationship(
        "ShoppingListItem", back_populates="shopping_list", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<ShoppingList id={self.id} name={self.name!r}>"


class ShoppingListItem(Base):
    __tablename__ = "shopping_list_items"
    __table_args__ = (UniqueConstraint("shopping_list_id", "item_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shopping_list_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("shopping_lists.id", ondelete="CASCADE"), nullable=False
    )
    item_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("items.id", ondelete="CASCADE"), nullable=False
    )
    quantity: Mapped[Decimal] = mapped_column(Numeric(10, 4), nullable=False, default=1)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    shopping_list: Mapped[ShoppingList] = relationship("ShoppingList", back_populates="items")
    item: Mapped[Item] = relationship("Item", back_populates="shopping_list_items")


# ─────────────────────────────────────────────────────────────────────────────
# SQLAlchemy event: auto-append to price_history on every StoreItem update
# ─────────────────────────────────────────────────────────────────────────────

@event.listens_for(StoreItem, "after_update")
@event.listens_for(StoreItem, "after_insert")
def _record_price_history(mapper, connection, target: StoreItem) -> None:
    connection.execute(
        PriceHistory.__table__.insert().values(
            store_item_id=target.id,
            price=target.price,
            unit_size=target.unit_size,
            per_unit_cost=target.per_unit_cost,
            in_stock=target.in_stock,
        )
    )
