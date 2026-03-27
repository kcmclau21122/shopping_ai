"""Price recording and querying service."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from shopping_ai.db.models import Item, PriceHistory, Store, StoreItem


def record_price(
    session: Session,
    store_id: int,
    item_id: int,
    price: Decimal,
    unit_size: Decimal,
    url: str | None = None,
    in_stock: bool = True,
    is_prime_eligible: bool = False,
    shipping_cost_override: Decimal | None = None,
) -> StoreItem:
    """Create or update the price of an item at a store. Price history is appended automatically."""
    if unit_size <= 0:
        raise ValueError("unit_size must be > 0")
    per_unit_cost = (price / unit_size).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)

    stmt = select(StoreItem).where(
        StoreItem.store_id == store_id,
        StoreItem.item_id == item_id,
    )
    store_item = session.scalar(stmt)

    if store_item is None:
        store_item = StoreItem(
            store_id=store_id,
            item_id=item_id,
            price=price,
            unit_size=unit_size,
            per_unit_cost=per_unit_cost,
            url=url,
            in_stock=in_stock,
            is_prime_eligible=is_prime_eligible,
            shipping_cost_override=shipping_cost_override,
        )
        session.add(store_item)
    else:
        store_item.price = price
        store_item.unit_size = unit_size
        store_item.per_unit_cost = per_unit_cost
        store_item.in_stock = in_stock
        store_item.is_prime_eligible = is_prime_eligible
        store_item.last_updated = datetime.now(timezone.utc)
        if url is not None:
            store_item.url = url
        if shipping_cost_override is not None:
            store_item.shipping_cost_override = shipping_cost_override

    session.flush()
    return store_item


def get_store_item(session: Session, store_id: int, item_id: int) -> StoreItem | None:
    return session.scalar(
        select(StoreItem).where(
            StoreItem.store_id == store_id,
            StoreItem.item_id == item_id,
        )
    )


def get_best_prices(
    session: Session,
    item_id: int,
    exclude_out_of_stock: bool = True,
) -> list[StoreItem]:
    """Return all StoreItem rows for an item, sorted by per_unit_cost ascending."""
    stmt = (
        select(StoreItem)
        .options(joinedload(StoreItem.store))
        .where(StoreItem.item_id == item_id)
        .join(Store)
        .where(Store.is_active.is_(True))
        .order_by(StoreItem.per_unit_cost)
    )
    if exclude_out_of_stock:
        stmt = stmt.where(StoreItem.in_stock.is_(True))
    return list(session.scalars(stmt))


def get_price_history(
    session: Session,
    store_id: int,
    item_id: int,
    days: int = 30,
) -> list[PriceHistory]:
    store_item = get_store_item(session, store_id, item_id)
    if store_item is None:
        return []
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    return list(
        session.scalars(
            select(PriceHistory)
            .where(
                PriceHistory.store_item_id == store_item.id,
                PriceHistory.recorded_at >= cutoff,
            )
            .order_by(PriceHistory.recorded_at.desc())
        )
    )


def compute_shipping_cost(
    store: Store,
    store_items: list[StoreItem],
    amazon_prime_enabled: bool = True,
    default_flat_shipping: Decimal = Decimal("6.99"),
) -> Decimal:
    """Compute the total shipping cost for a batch of items from one store."""
    if not store.is_online:
        return Decimal("0")

    subtotal = sum(si.price for si in store_items)

    if store.has_prime and amazon_prime_enabled:
        non_prime = [si for si in store_items if not si.is_prime_eligible]
        if not non_prime:
            return Decimal("0")
        total_ship = Decimal("0")
        for si in non_prime:
            if si.shipping_cost_override is not None:
                total_ship += si.shipping_cost_override
            elif store.flat_shipping_cost is not None:
                total_ship += store.flat_shipping_cost
            else:
                total_ship += default_flat_shipping
        return total_ship

    if store.free_shipping_threshold is not None and subtotal >= store.free_shipping_threshold:
        return Decimal("0")

    if store.flat_shipping_cost is not None:
        return store.flat_shipping_cost

    return default_flat_shipping
