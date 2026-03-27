"""Shopping AI CLI — entry point for all commands."""

from __future__ import annotations

import csv
import io
import json
import sys
from decimal import Decimal

import click
from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich import box

from shopping_ai.config import get_settings
from shopping_ai.db.connection import get_session
from shopping_ai.db.models import UnitType

console = Console()


def _abort(msg: str) -> None:
    console.print(f"[bold red]Error:[/bold red] {msg}")
    sys.exit(1)


# ─────────────────────────────────────────────────────────────────────────────
# Root command group
# ─────────────────────────────────────────────────────────────────────────────

@click.group()
def cli() -> None:
    """Shopping AI: find the cheapest combination of stores for your list."""


# ─────────────────────────────────────────────────────────────────────────────
# store commands
# ─────────────────────────────────────────────────────────────────────────────

@cli.group()
def store() -> None:
    """Manage stores."""


@store.command("add")
@click.option("--name", required=True, help="Store name")
@click.option("--online/--local", default=False, help="Online or local store")
@click.option("--url", default=None, help="Base URL")
@click.option("--free-ship-threshold", type=float, default=None, help="Free shipping above this amount ($)")
@click.option("--ship-cost", type=float, default=None, help="Flat shipping cost ($)")
@click.option("--prime", is_flag=True, default=False, help="Amazon Prime account (free shipping on Prime items)")
@click.option("--scraper", default=None, help="Scraper class name (e.g. amazon, walmart)")
def store_add(name, online, url, free_ship_threshold, ship_cost, prime, scraper) -> None:
    """Add a new store."""
    from shopping_ai.stores.service import add_store
    with get_session() as session:
        s = add_store(
            session,
            name=name,
            is_online=online,
            base_url=url,
            free_shipping_threshold=Decimal(str(free_ship_threshold)) if free_ship_threshold else None,
            flat_shipping_cost=Decimal(str(ship_cost)) if ship_cost else None,
            has_prime=prime,
            scraper_class=scraper,
        )
        console.print(f"[green]Added store[/green] id={s.id} name={s.name!r} ({'Online' if s.is_online else 'Local'})")


@store.command("remove")
@click.argument("store_id", type=int)
@click.option("--soft", is_flag=True, default=False, help="Soft-delete (deactivate) instead of hard-delete")
def store_remove(store_id, soft) -> None:
    """Remove (or deactivate) a store."""
    from shopping_ai.stores.service import deactivate_store, remove_store
    with get_session() as session:
        if soft:
            s = deactivate_store(session, store_id)
            console.print(f"[yellow]Deactivated[/yellow] store id={s.id} {s.name!r}")
        else:
            from shopping_ai.stores.service import get_store
            s = get_store(session, store_id)
            name = s.name
            if not click.confirm(f"Hard-delete store '{name}' and all its price data?"):
                console.print("Cancelled.")
                return
            remove_store(session, store_id)
            console.print(f"[red]Deleted[/red] store {name!r}")


@store.command("list")
@click.option("--all", "show_all", is_flag=True, default=False, help="Include inactive stores")
def store_list(show_all) -> None:
    """List all stores."""
    from shopping_ai.stores.service import list_stores
    with get_session() as session:
        stores = list_stores(session, active_only=not show_all)
        t = Table(title="Stores", box=box.SIMPLE_HEAVY)
        t.add_column("ID", style="dim", width=5)
        t.add_column("Name", style="bold")
        t.add_column("Type", width=8)
        t.add_column("Free Ship $", width=12)
        t.add_column("Flat Ship $", width=12)
        t.add_column("Prime", width=6)
        t.add_column("Scraper", width=12)
        t.add_column("Active", width=7)
        for s in stores:
            t.add_row(
                str(s.id),
                s.name,
                "Online" if s.is_online else "Local",
                f"${s.free_shipping_threshold}" if s.free_shipping_threshold is not None else "-",
                f"${s.flat_shipping_cost}" if s.flat_shipping_cost is not None else "-",
                "Yes" if s.has_prime else "No",
                s.scraper_class or "-",
                "[green]Yes[/green]" if s.is_active else "[red]No[/red]",
            )
        console.print(t)


@store.command("show")
@click.argument("store_id", type=int)
def store_show(store_id) -> None:
    """Show details for a store."""
    from shopping_ai.stores.service import get_store
    with get_session() as session:
        s = get_store(session, store_id)
        console.print(Panel(
            f"[bold]{s.name}[/bold]\n"
            f"Type: {'Online' if s.is_online else 'Local'}\n"
            f"URL: {s.base_url or 'N/A'}\n"
            f"Free shipping threshold: {'$' + str(s.free_shipping_threshold) if s.free_shipping_threshold is not None else 'N/A'}\n"
            f"Flat shipping: {'$' + str(s.flat_shipping_cost) if s.flat_shipping_cost is not None else 'N/A'}\n"
            f"Has Prime: {'Yes' if s.has_prime else 'No'}\n"
            f"Scraper: {s.scraper_class or 'None (manual entry)'}\n"
            f"Active: {'Yes' if s.is_active else 'No'}",
            title=f"Store #{s.id}",
        ))


# ─────────────────────────────────────────────────────────────────────────────
# item commands
# ─────────────────────────────────────────────────────────────────────────────

@cli.group()
def item() -> None:
    """Manage items to track."""


@item.command("add")
@click.option("--name", required=True, help="Item name")
@click.option(
    "--unit", "unit_type", required=True,
    type=click.Choice([u.value for u in UnitType], case_sensitive=False),
    help="Unit of measure",
)
@click.option("--brand", default=None)
@click.option("--category", default=None)
@click.option("--description", default=None)
@click.option("--upc", default=None)
def item_add(name, unit_type, brand, category, description, upc) -> None:
    """Add an item to track."""
    from shopping_ai.items.service import add_item
    with get_session() as session:
        it = add_item(session, name=name, unit_type=unit_type, brand=brand,
                      category=category, description=description, upc=upc)
        console.print(f"[green]Added item[/green] id={it.id} {it.name!r} (per {it.unit_type.value})")


@item.command("remove")
@click.argument("item_id", type=int)
@click.option("--soft", is_flag=True, default=False, help="Deactivate instead of delete")
def item_remove(item_id, soft) -> None:
    """Remove or deactivate an item."""
    from shopping_ai.items.service import deactivate_item, remove_item, get_item
    with get_session() as session:
        if soft:
            it = deactivate_item(session, item_id)
            console.print(f"[yellow]Deactivated[/yellow] item id={it.id} {it.name!r}")
        else:
            it = get_item(session, item_id)
            name = it.name
            if not click.confirm(f"Hard-delete item '{name}' and all its price data?"):
                console.print("Cancelled.")
                return
            remove_item(session, item_id)
            console.print(f"[red]Deleted[/red] item {name!r}")


@item.command("list")
@click.option("--category", default=None)
@click.option("--all", "show_all", is_flag=True, default=False)
def item_list(category, show_all) -> None:
    """List tracked items."""
    from shopping_ai.items.service import list_items
    with get_session() as session:
        items = list_items(session, category=category, active_only=not show_all)
        t = Table(title="Items", box=box.SIMPLE_HEAVY)
        t.add_column("ID", style="dim", width=5)
        t.add_column("Name", style="bold")
        t.add_column("Brand", width=15)
        t.add_column("Category", width=15)
        t.add_column("Unit", width=8)
        t.add_column("UPC", width=14)
        for it in items:
            t.add_row(
                str(it.id), it.name, it.brand or "-",
                it.category or "-", it.unit_type.value, it.upc or "-",
            )
        console.print(t)


@item.command("search")
@click.argument("query")
def item_search(query) -> None:
    """Search items by name/brand/category."""
    from shopping_ai.items.service import search_items
    with get_session() as session:
        results = search_items(session, query)
        if not results:
            console.print(f"No items matching [bold]{query!r}[/bold]")
            return
        t = Table(title=f"Search: {query!r}", box=box.SIMPLE_HEAVY)
        t.add_column("ID", style="dim", width=5)
        t.add_column("Name", style="bold")
        t.add_column("Brand", width=15)
        t.add_column("Category", width=15)
        t.add_column("Unit", width=8)
        for it in results:
            t.add_row(str(it.id), it.name, it.brand or "-", it.category or "-", it.unit_type.value)
        console.print(t)


# ─────────────────────────────────────────────────────────────────────────────
# price commands
# ─────────────────────────────────────────────────────────────────────────────

@cli.group()
def price() -> None:
    """Record and compare prices."""


@price.command("set")
@click.option("--store", "store_id", required=True, type=int)
@click.option("--item", "item_id", required=True, type=int)
@click.option("--price", "price_val", required=True, type=str, help="Package price (e.g. 4.99)")
@click.option("--unit-size", required=True, type=str, help="Number of units in the package")
@click.option("--url", default=None, help="Product URL for scraping")
@click.option("--out-of-stock", is_flag=True, default=False)
@click.option("--prime-eligible", is_flag=True, default=False, help="Is this item Amazon Prime eligible?")
@click.option("--ship-override", type=str, default=None, help="Override shipping cost for this item ($)")
def price_set(store_id, item_id, price_val, unit_size, url, out_of_stock, prime_eligible, ship_override) -> None:
    """Record or update the price of an item at a store."""
    from shopping_ai.prices.service import record_price
    with get_session() as session:
        si = record_price(
            session,
            store_id=store_id,
            item_id=item_id,
            price=Decimal(price_val),
            unit_size=Decimal(unit_size),
            url=url,
            in_stock=not out_of_stock,
            is_prime_eligible=prime_eligible,
            shipping_cost_override=Decimal(ship_override) if ship_override else None,
        )
        console.print(
            f"[green]Saved[/green] store={store_id} item={item_id} "
            f"price=${si.price} / {si.unit_size} units = "
            f"[bold]${si.per_unit_cost}/unit[/bold]"
        )


@price.command("best")
@click.argument("item_id", type=int)
def price_best(item_id) -> None:
    """Show cheapest store for an item."""
    from shopping_ai.prices.service import get_best_prices
    with get_session() as session:
        results = get_best_prices(session, item_id)
        if not results:
            console.print(f"No prices found for item id={item_id}")
            return
        best = results[0]
        console.print(
            f"Best price for item {item_id}: [bold green]${best.per_unit_cost}/unit[/bold green] "
            f"at [bold]{best.store.name}[/bold] (${best.price} for {best.unit_size} units)"
        )


@price.command("compare")
@click.argument("item_id", type=int)
def price_compare(item_id) -> None:
    """Compare prices across all stores for an item."""
    from shopping_ai.prices.service import get_best_prices
    from shopping_ai.items.service import get_item
    with get_session() as session:
        item_obj = get_item(session, item_id)
        results = get_best_prices(session, item_id, exclude_out_of_stock=False)
        if not results:
            console.print(f"No prices found for item id={item_id}")
            return
        t = Table(title=f"Price Comparison: {item_obj.name}", box=box.SIMPLE_HEAVY)
        t.add_column("Store", style="bold")
        t.add_column("Type", width=8)
        t.add_column("Price", width=10)
        t.add_column("Qty", width=6)
        t.add_column("Per Unit", width=12)
        t.add_column("In Stock", width=9)
        t.add_column("Prime", width=6)
        for idx, si in enumerate(results):
            style = "bold green" if idx == 0 else ""
            t.add_row(
                si.store.name,
                "Online" if si.store.is_online else "Local",
                f"${si.price}",
                str(si.unit_size),
                f"[{style}]${si.per_unit_cost}/{item_obj.unit_type.value}[/{style}]" if style else f"${si.per_unit_cost}/{item_obj.unit_type.value}",
                "[green]Yes[/green]" if si.in_stock else "[red]No[/red]",
                "Yes" if si.is_prime_eligible else "No",
            )
        console.print(t)


@price.command("history")
@click.option("--store", "store_id", required=True, type=int)
@click.option("--item", "item_id", required=True, type=int)
@click.option("--days", default=30, type=int)
def price_history(store_id, item_id, days) -> None:
    """Show price history for an item at a store."""
    from shopping_ai.prices.service import get_price_history
    with get_session() as session:
        history = get_price_history(session, store_id, item_id, days=days)
        if not history:
            console.print(f"No price history for store={store_id} item={item_id} in the last {days} days")
            return
        t = Table(title=f"Price History (last {days} days)", box=box.SIMPLE_HEAVY)
        t.add_column("Date", width=22)
        t.add_column("Price", width=10)
        t.add_column("Qty", width=6)
        t.add_column("Per Unit", width=12)
        t.add_column("In Stock", width=9)
        for h in history:
            t.add_row(
                str(h.recorded_at)[:19],
                f"${h.price}",
                str(h.unit_size),
                f"${h.per_unit_cost}/unit",
                "[green]Yes[/green]" if h.in_stock else "[red]No[/red]",
            )
        console.print(t)


# ─────────────────────────────────────────────────────────────────────────────
# list (shopping list) commands
# ─────────────────────────────────────────────────────────────────────────────

@cli.group("list")
def shopping_list() -> None:
    """Manage shopping lists."""


@shopping_list.command("create")
@click.option("--name", required=True)
@click.option("--notes", default=None)
def list_create(name, notes) -> None:
    """Create a new shopping list."""
    from shopping_ai.db.models import ShoppingList
    with get_session() as session:
        sl = ShoppingList(name=name, notes=notes)
        session.add(sl)
        session.flush()
        console.print(f"[green]Created list[/green] id={sl.id} {sl.name!r}")


@shopping_list.command("add-item")
@click.argument("list_id", type=int)
@click.option("--item", "item_id", required=True, type=int)
@click.option("--qty", default="1", type=str, help="Quantity")
@click.option("--notes", default=None)
def list_add_item(list_id, item_id, qty, notes) -> None:
    """Add an item to a shopping list."""
    from shopping_ai.db.models import ShoppingListItem, ShoppingList
    from shopping_ai.items.service import get_item
    with get_session() as session:
        sl = session.get(ShoppingList, list_id)
        if sl is None:
            _abort(f"Shopping list id={list_id} not found")
        item_obj = get_item(session, item_id)
        sli = ShoppingListItem(
            shopping_list_id=list_id,
            item_id=item_id,
            quantity=Decimal(qty),
            notes=notes,
        )
        session.add(sli)
        session.flush()
        console.print(f"[green]Added[/green] {item_obj.name!r} (qty={qty}) to list {sl.name!r}")


@shopping_list.command("remove-item")
@click.argument("list_id", type=int)
@click.option("--item", "item_id", required=True, type=int)
def list_remove_item(list_id, item_id) -> None:
    """Remove an item from a shopping list."""
    from sqlalchemy import delete
    from shopping_ai.db.models import ShoppingListItem
    with get_session() as session:
        session.execute(
            delete(ShoppingListItem).where(
                ShoppingListItem.shopping_list_id == list_id,
                ShoppingListItem.item_id == item_id,
            )
        )
        console.print(f"Removed item id={item_id} from list id={list_id}")


@shopping_list.command("show")
@click.argument("list_id", type=int)
def list_show(list_id) -> None:
    """Show contents of a shopping list."""
    from shopping_ai.db.models import ShoppingList, ShoppingListItem
    from sqlalchemy.orm import joinedload
    with get_session() as session:
        sl = session.get(ShoppingList, list_id)
        if sl is None:
            _abort(f"Shopping list id={list_id} not found")
        items = list(session.scalars(
            __import__("sqlalchemy", fromlist=["select"]).select(ShoppingListItem)
            .options(joinedload(ShoppingListItem.item))
            .where(ShoppingListItem.shopping_list_id == list_id)
        ))
        t = Table(title=f"List #{list_id}: {sl.name}", box=box.SIMPLE_HEAVY)
        t.add_column("Item ID", style="dim", width=8)
        t.add_column("Name", style="bold")
        t.add_column("Unit", width=8)
        t.add_column("Qty", width=6)
        t.add_column("Notes", width=20)
        for sli in items:
            t.add_row(
                str(sli.item_id), sli.item.name,
                sli.item.unit_type.value, str(sli.quantity), sli.notes or "-",
            )
        console.print(t)


@shopping_list.command("delete")
@click.argument("list_id", type=int)
def list_delete(list_id) -> None:
    """Delete a shopping list."""
    from shopping_ai.db.models import ShoppingList
    with get_session() as session:
        sl = session.get(ShoppingList, list_id)
        if sl is None:
            _abort(f"Shopping list id={list_id} not found")
        name = sl.name
        if not click.confirm(f"Delete list '{name}'?"):
            console.print("Cancelled.")
            return
        session.delete(sl)
        console.print(f"[red]Deleted[/red] list {name!r}")


@shopping_list.command("lists")
def list_all() -> None:
    """Show all shopping lists."""
    from shopping_ai.db.models import ShoppingList
    from sqlalchemy import select as sa_select, func
    from shopping_ai.db.models import ShoppingListItem
    with get_session() as session:
        lists = list(session.scalars(sa_select(ShoppingList).order_by(ShoppingList.name)))
        t = Table(title="Shopping Lists", box=box.SIMPLE_HEAVY)
        t.add_column("ID", style="dim", width=5)
        t.add_column("Name", style="bold")
        t.add_column("Items", width=6)
        t.add_column("Notes", width=30)
        for sl in lists:
            count = session.scalar(
                sa_select(func.count()).where(ShoppingListItem.shopping_list_id == sl.id)
            )
            t.add_row(str(sl.id), sl.name, str(count), sl.notes or "-")
        console.print(t)


# ─────────────────────────────────────────────────────────────────────────────
# optimize command
# ─────────────────────────────────────────────────────────────────────────────

@cli.command("optimize")
@click.argument("list_id", type=int)
@click.option("--strategy", type=click.Choice(["greedy", "ilp"]), default="greedy")
@click.option("--max-stores", type=int, default=None, help="Hard cap on number of stores")
@click.option("--no-online", is_flag=True, default=False, help="Exclude online stores")
@click.option("--prefer-local", is_flag=True, default=False, help="Prefer local stores when equal cost")
@click.option("--export", type=click.Choice(["csv", "json"]), default=None)
def optimize_cmd(list_id, strategy, max_stores, no_online, prefer_local, export) -> None:
    """Optimize a shopping list — find the cheapest store combination."""
    from shopping_ai.optimizer.engine import optimize
    from shopping_ai.optimizer.models import OptimizationRequest

    settings = get_settings()
    request = OptimizationRequest(
        shopping_list_id=list_id,
        max_stores=max_stores,
        allow_online=not no_online,
        prefer_local=prefer_local,
        strategy=strategy,
    )

    with get_session() as session:
        plan = optimize(session, request, settings)

    if export == "json":
        data = {
            "total_cost": str(plan.total_cost),
            "total_stores": plan.total_stores,
            "savings_vs_worst": str(plan.savings_vs_worst),
            "store_assignments": [
                {
                    "store": a.store.name,
                    "store_type": "Online" if a.store.is_online else "Local",
                    "items": [
                        {
                            "name": it.name,
                            "price": str(si.price),
                            "unit_size": str(si.unit_size),
                            "per_unit_cost": str(si.per_unit_cost),
                        }
                        for it, si in a.assignments
                    ],
                    "subtotal": str(a.items_subtotal),
                    "shipping": str(a.shipping_cost),
                    "total": str(a.total),
                }
                for a in plan.store_assignments
            ],
            "uncovered_items": [it.name for it in plan.uncovered_items],
        }
        click.echo(json.dumps(data, indent=2))
        return

    if export == "csv":
        writer = csv.writer(sys.stdout)
        writer.writerow(["Store", "Type", "Item", "Price", "Unit Size", "Per Unit Cost", "Shipping (store)"])
        for a in plan.store_assignments:
            for it, si in a.assignments:
                writer.writerow([
                    a.store.name,
                    "Online" if a.store.is_online else "Local",
                    it.name,
                    str(si.price),
                    str(si.unit_size),
                    str(si.per_unit_cost),
                    str(a.shipping_cost),
                ])
        return

    # Rich terminal display
    for a in plan.store_assignments:
        t = Table(box=box.ROUNDED)
        t.add_column("Item", style="bold")
        t.add_column("Price", width=10)
        t.add_column("Qty", width=6)
        t.add_column("Per Unit", width=14)
        for it, si in a.assignments:
            t.add_row(it.name, f"${si.price}", str(si.unit_size), f"${si.per_unit_cost}/unit")

        store_label = f"{'[cyan]Online[/cyan]' if a.store.is_online else '[yellow]Local[/yellow]'}"
        panel_content = str(t) + (
            f"\nSubtotal:  ${a.items_subtotal}\n"
            f"Shipping:  ${a.shipping_cost}\n"
            f"[bold]Total:     ${a.total}[/bold]"
        )
        console.print(Panel(
            t,
            title=f"[bold]{a.store.name}[/bold]  {store_label}",
            subtitle=f"Subtotal ${a.items_subtotal}  |  Shipping ${a.shipping_cost}  |  Total [bold]${a.total}[/bold]",
        ))

    if plan.uncovered_items:
        console.print(f"[yellow]Items with no price data:[/yellow] {', '.join(it.name for it in plan.uncovered_items)}")

    console.print(
        f"\n[bold]Total cost: ${plan.total_cost}[/bold]  |  "
        f"Stores: {plan.total_stores}  |  "
        f"[green]Savings vs worst: ${plan.savings_vs_worst}[/green]  |  "
        f"Strategy: {strategy}"
    )


if __name__ == "__main__":
    cli()
