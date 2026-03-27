"""Dataclasses for the optimizer output."""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from typing import Literal

from shopping_ai.db.models import Item, Store, StoreItem


@dataclass
class OptimizationRequest:
    shopping_list_id: int
    max_stores: int | None = None
    allow_online: bool = True
    prefer_local: bool = False
    strategy: Literal["greedy", "ilp"] = "greedy"


@dataclass
class StoreAssignment:
    store: Store
    assignments: list[tuple[Item, StoreItem]] = field(default_factory=list)
    shipping_cost: Decimal = Decimal("0")

    @property
    def items_subtotal(self) -> Decimal:
        return sum(si.price for _, si in self.assignments)

    @property
    def total(self) -> Decimal:
        return self.items_subtotal + self.shipping_cost


@dataclass
class ShoppingPlan:
    store_assignments: list[StoreAssignment] = field(default_factory=list)
    uncovered_items: list[Item] = field(default_factory=list)
    savings_vs_worst: Decimal = Decimal("0")

    @property
    def total_cost(self) -> Decimal:
        return sum(a.total for a in self.store_assignments)

    @property
    def total_stores(self) -> int:
        return len(self.store_assignments)
