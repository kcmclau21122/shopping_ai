"""Store CRUD service."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from shopping_ai.db.models import Store


def add_store(
    session: Session,
    name: str,
    is_online: bool,
    base_url: str | None = None,
    free_shipping_threshold: Decimal | None = None,
    flat_shipping_cost: Decimal | None = None,
    has_prime: bool = False,
    scraper_class: str | None = None,
) -> Store:
    store = Store(
        name=name,
        is_online=is_online,
        base_url=base_url,
        free_shipping_threshold=free_shipping_threshold,
        flat_shipping_cost=flat_shipping_cost,
        has_prime=has_prime,
        scraper_class=scraper_class,
    )
    session.add(store)
    session.flush()
    return store


def remove_store(session: Session, store_id: int) -> None:
    """Hard-delete a store and all its store_items (cascades)."""
    store = get_store(session, store_id)
    session.delete(store)


def deactivate_store(session: Session, store_id: int) -> Store:
    """Soft-delete: marks store inactive without removing price history."""
    store = get_store(session, store_id)
    store.is_active = False
    session.flush()
    return store


def get_store(session: Session, store_id: int) -> Store:
    store = session.get(Store, store_id)
    if store is None:
        raise ValueError(f"Store with id={store_id} not found")
    return store


def get_store_by_name(session: Session, name: str) -> Store | None:
    return session.scalar(select(Store).where(Store.name == name))


def list_stores(session: Session, active_only: bool = True) -> list[Store]:
    stmt = select(Store).order_by(Store.name)
    if active_only:
        stmt = stmt.where(Store.is_active.is_(True))
    return list(session.scalars(stmt))
