"""Shopping optimizer: greedy set-cover and ILP strategies."""

from __future__ import annotations

import logging
from collections import defaultdict
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from shopping_ai.config import Settings
from shopping_ai.db.models import Item, ShoppingList, ShoppingListItem, Store, StoreItem
from shopping_ai.optimizer.models import OptimizationRequest, ShoppingPlan, StoreAssignment
from shopping_ai.prices.service import compute_shipping_cost

logger = logging.getLogger(__name__)

_INF = Decimal("9999999")


def optimize(session: Session, request: OptimizationRequest, settings: Settings) -> ShoppingPlan:
    """Entry point — dispatches to greedy or ILP strategy."""
    shopping_list = session.get(ShoppingList, request.shopping_list_id)
    if shopping_list is None:
        raise ValueError(f"Shopping list id={request.shopping_list_id} not found")

    if request.strategy == "ilp":
        return _ilp_optimize(session, request, settings, shopping_list)
    return _greedy_optimize(session, request, settings, shopping_list)


# ─────────────────────────────────────────────────────────────────────────────
# Shared helpers
# ─────────────────────────────────────────────────────────────────────────────

def _load_data(
    session: Session,
    shopping_list: ShoppingList,
    allow_online: bool,
) -> tuple[list[Item], dict[int, list[StoreItem]]]:
    """Return items on the list and a mapping item_id → list[StoreItem] sorted by per_unit_cost."""
    list_items_rows = list(
        session.scalars(
            select(ShoppingListItem)
            .options(joinedload(ShoppingListItem.item))
            .where(ShoppingListItem.shopping_list_id == shopping_list.id)
        )
    )
    items = [row.item for row in list_items_rows]

    prices_by_item: dict[int, list[StoreItem]] = {}
    for item in items:
        stmt = (
            select(StoreItem)
            .options(joinedload(StoreItem.store))
            .join(Store)
            .where(
                StoreItem.item_id == item.id,
                StoreItem.in_stock.is_(True),
                Store.is_active.is_(True),
            )
            .order_by(StoreItem.per_unit_cost)
        )
        if not allow_online:
            stmt = stmt.where(Store.is_online.is_(False))
        prices_by_item[item.id] = list(session.scalars(stmt))

    return items, prices_by_item


def _best_price_for_item(
    item_id: int,
    prices_by_item: dict[int, list[StoreItem]],
    selected_store_ids: set[int],
) -> StoreItem | None:
    """Return cheapest StoreItem from already-selected stores, else cheapest overall."""
    candidates = prices_by_item.get(item_id, [])
    # Prefer already-selected stores (avoids adding new stores)
    for si in candidates:
        if si.store_id in selected_store_ids:
            return si
    return candidates[0] if candidates else None


# ─────────────────────────────────────────────────────────────────────────────
# Greedy strategy
# ─────────────────────────────────────────────────────────────────────────────

def _greedy_optimize(
    session: Session,
    request: OptimizationRequest,
    settings: Settings,
    shopping_list: ShoppingList,
) -> ShoppingPlan:
    items, prices_by_item = _load_data(session, shopping_list, request.allow_online)

    uncovered = {item.id: item for item in items}
    covered: dict[int, StoreItem] = {}  # item_id → chosen StoreItem

    # Gather all candidate stores
    store_ids: set[int] = set()
    for sis in prices_by_item.values():
        for si in sis:
            store_ids.add(si.store_id)

    stores: dict[int, Store] = {
        s.id: s
        for s in session.scalars(select(Store).where(Store.id.in_(store_ids)))
    }

    selected_store_ids: set[int] = set()

    while uncovered:
        best_store_id: int | None = None
        best_score = Decimal("-1")
        best_assignments: dict[int, StoreItem] = {}

        for store_id, store in stores.items():
            if request.prefer_local and store.is_online and len(selected_store_ids) > 0:
                continue
            if request.max_stores and len(selected_store_ids) >= request.max_stores:
                # Can only reassign to already-selected stores now
                break

            # Items from this store that are NOT yet covered
            new_items: dict[int, StoreItem] = {}
            for item_id in uncovered:
                for si in prices_by_item.get(item_id, []):
                    if si.store_id == store_id:
                        new_items[item_id] = si
                        break

            if not new_items:
                continue

            # Compute marginal value: savings vs worst-case price
            marginal_value = Decimal("0")
            for item_id, si in new_items.items():
                all_prices = prices_by_item.get(item_id, [])
                worst = all_prices[-1].per_unit_cost if all_prices else si.per_unit_cost
                marginal_value += worst - si.per_unit_cost

            # Estimate shipping cost for these items + already-covered items at this store
            covered_at_store = [
                covered_si for covered_si in covered.values()
                if covered_si.store_id == store_id
            ]
            total_items_at_store = list(new_items.values()) + covered_at_store
            ship = compute_shipping_cost(
                store, total_items_at_store,
                amazon_prime_enabled=settings.amazon_prime_enabled,
            )

            # Score: marginal savings minus marginal shipping / (1 if already selected else shipping)
            already_selected = store_id in selected_store_ids
            marginal_ship = Decimal("0") if already_selected else ship
            score = marginal_value - marginal_ship

            if score > best_score:
                best_score = score
                best_store_id = store_id
                best_assignments = new_items

        if best_store_id is None:
            # No store can cover remaining items
            break

        selected_store_ids.add(best_store_id)
        for item_id, si in best_assignments.items():
            covered[item_id] = si
            del uncovered[item_id]

    # Post-process: for covered items, check if a cheaper already-selected store can serve them
    for item_id in list(covered.keys()):
        current_si = covered[item_id]
        for si in prices_by_item.get(item_id, []):
            if si.store_id in selected_store_ids and si.per_unit_cost < current_si.per_unit_cost:
                covered[item_id] = si
                break

    # Build StoreAssignment objects
    assignments_by_store: dict[int, StoreAssignment] = {}
    for item_id, si in covered.items():
        store = stores[si.store_id]
        if si.store_id not in assignments_by_store:
            assignments_by_store[si.store_id] = StoreAssignment(store=store)
        item = session.get(Item, item_id)
        assignments_by_store[si.store_id].assignments.append((item, si))

    # Compute final shipping per store
    for store_id, assignment in assignments_by_store.items():
        store = stores[store_id]
        store_items = [si for _, si in assignment.assignments]
        assignment.shipping_cost = compute_shipping_cost(
            store, store_items, amazon_prime_enabled=settings.amazon_prime_enabled
        )

    # Compute savings vs worst case
    worst_total = Decimal("0")
    for item_id in covered:
        all_prices = prices_by_item.get(item_id, [])
        if all_prices:
            worst_total += all_prices[-1].price

    plan = ShoppingPlan(
        store_assignments=list(assignments_by_store.values()),
        uncovered_items=list(uncovered.values()),
        savings_vs_worst=worst_total - sum(a.items_subtotal for a in assignments_by_store.values()),
    )
    return plan


# ─────────────────────────────────────────────────────────────────────────────
# ILP strategy (exact, requires PuLP)
# ─────────────────────────────────────────────────────────────────────────────

def _ilp_optimize(
    session: Session,
    request: OptimizationRequest,
    settings: Settings,
    shopping_list: ShoppingList,
) -> ShoppingPlan:
    try:
        import pulp
    except ImportError:
        logger.warning("PuLP not installed, falling back to greedy strategy")
        return _greedy_optimize(session, request, settings, shopping_list)

    items, prices_by_item = _load_data(session, shopping_list, request.allow_online)

    if not items:
        return ShoppingPlan()

    # Gather stores
    store_ids: set[int] = set()
    for sis in prices_by_item.values():
        for si in sis:
            store_ids.add(si.store_id)
    stores: dict[int, Store] = {
        s.id: s
        for s in session.scalars(select(Store).where(Store.id.in_(store_ids)))
    }

    store_id_list = list(store_ids)
    item_id_list = [item.id for item in items]

    # Build price lookup: (item_id, store_id) → StoreItem
    price_lookup: dict[tuple[int, int], StoreItem] = {}
    for sis in prices_by_item.values():
        for si in sis:
            price_lookup[(si.item_id, si.store_id)] = si

    prob = pulp.LpProblem("shopping_optimizer", pulp.LpMinimize)

    # Decision variables
    x = {
        (i, s): pulp.LpVariable(f"x_{i}_{s}", cat="Binary")
        for i in item_id_list
        for s in store_id_list
        if (i, s) in price_lookup
    }
    y = {s: pulp.LpVariable(f"y_{s}", cat="Binary") for s in store_id_list}

    # λ: penalty per store to minimize number of stores (tunable)
    store_penalty = Decimal("0.50")

    # Objective: minimize total item cost + estimated shipping + store penalty
    item_cost_terms = [
        float(price_lookup[(i, s)].price) * x[(i, s)]
        for (i, s) in x
    ]
    # Flat shipping approximation per store (use store.flat_shipping_cost or default)
    ship_terms = [
        float(stores[s].flat_shipping_cost or Decimal("6.99")) * y[s]
        for s in store_id_list
        if stores[s].is_online
    ]
    penalty_terms = [float(store_penalty) * y[s] for s in store_id_list]

    prob += pulp.lpSum(item_cost_terms + ship_terms + penalty_terms)

    # Constraints: each item bought exactly once
    for i in item_id_list:
        available_stores = [s for s in store_id_list if (i, s) in x]
        if available_stores:
            prob += pulp.lpSum(x[(i, s)] for s in available_stores) == 1
        # else: item will end up in uncovered_items

    # Constraints: can only buy at store if store is selected
    for (i, s) in x:
        prob += x[(i, s)] <= y[s]

    # Optional: max stores constraint
    if request.max_stores is not None:
        prob += pulp.lpSum(y[s] for s in store_id_list) <= request.max_stores

    # Solve
    prob.solve(pulp.PULP_CBC_CMD(msg=0))

    if pulp.LpStatus[prob.status] not in ("Optimal", "Feasible"):
        logger.warning("ILP solver returned status %s, falling back to greedy", pulp.LpStatus[prob.status])
        return _greedy_optimize(session, request, settings, shopping_list)

    # Extract solution
    covered: dict[int, StoreItem] = {}
    for (i, s), var in x.items():
        if pulp.value(var) and pulp.value(var) > 0.5:
            covered[i] = price_lookup[(i, s)]

    uncovered_items = [item for item in items if item.id not in covered]

    # Build assignments
    assignments_by_store: dict[int, StoreAssignment] = {}
    for item_id, si in covered.items():
        store = stores[si.store_id]
        if si.store_id not in assignments_by_store:
            assignments_by_store[si.store_id] = StoreAssignment(store=store)
        item = session.get(Item, item_id)
        assignments_by_store[si.store_id].assignments.append((item, si))

    for store_id, assignment in assignments_by_store.items():
        store = stores[store_id]
        store_items = [si for _, si in assignment.assignments]
        assignment.shipping_cost = compute_shipping_cost(
            store, store_items, amazon_prime_enabled=settings.amazon_prime_enabled
        )

    worst_total = Decimal("0")
    for item_id in covered:
        all_prices = prices_by_item.get(item_id, [])
        if all_prices:
            worst_total += all_prices[-1].price

    return ShoppingPlan(
        store_assignments=list(assignments_by_store.values()),
        uncovered_items=uncovered_items,
        savings_vs_worst=worst_total - sum(a.items_subtotal for a in assignments_by_store.values()),
    )
