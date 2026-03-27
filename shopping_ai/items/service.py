"""Item CRUD service."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from shopping_ai.db.models import Item, UnitType


def add_item(
    session: Session,
    name: str,
    unit_type: str,
    brand: str | None = None,
    category: str | None = None,
    description: str | None = None,
    upc: str | None = None,
) -> Item:
    try:
        ut = UnitType(unit_type)
    except ValueError:
        valid = ", ".join(u.value for u in UnitType)
        raise ValueError(f"Invalid unit_type {unit_type!r}. Valid values: {valid}")

    item = Item(
        name=name,
        unit_type=ut,
        brand=brand,
        category=category,
        description=description,
        upc=upc,
    )
    session.add(item)
    session.flush()
    return item


def remove_item(session: Session, item_id: int) -> None:
    """Hard-delete an item and all related rows (cascades)."""
    item = get_item(session, item_id)
    session.delete(item)


def deactivate_item(session: Session, item_id: int) -> Item:
    item = get_item(session, item_id)
    item.is_active = False
    session.flush()
    return item


def get_item(session: Session, item_id: int) -> Item:
    item = session.get(Item, item_id)
    if item is None:
        raise ValueError(f"Item with id={item_id} not found")
    return item


def list_items(session: Session, category: str | None = None, active_only: bool = True) -> list[Item]:
    stmt = select(Item).order_by(Item.name)
    if active_only:
        stmt = stmt.where(Item.is_active.is_(True))
    if category:
        stmt = stmt.where(Item.category == category)
    return list(session.scalars(stmt))


def search_items(session: Session, query: str, active_only: bool = True) -> list[Item]:
    q = f"%{query.lower()}%"
    stmt = (
        select(Item)
        .where(
            (Item.name.ilike(q))
            | (Item.brand.ilike(q))
            | (Item.category.ilike(q))
        )
        .order_by(Item.name)
    )
    if active_only:
        stmt = stmt.where(Item.is_active.is_(True))
    return list(session.scalars(stmt))
