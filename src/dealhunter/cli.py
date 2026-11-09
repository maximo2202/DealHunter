import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn

from .core.models import FilterRule, WatchlistItem, Availability, Product
from .core.storage import storage, Storage
from .core.engine import matching_engine, parse_site_spec
from .scrapers import TiendaNubeScraper, ShopifyScraper, WooCommerceScraper, GenericJsonLdScraper
from .scheduler import scheduler
from .core.models import FilterRule as FilterRulePydantic

app = typer.Typer(name="dealhunter", help="Personal deal tracker for online stores", rich_markup_mode="rich")
console = Console()

CONFIG_DIR = Path(__file__).parent.parent.parent / "config"
FILTERS_FILE = CONFIG_DIR / "filters.yaml"
SITES_FILE = CONFIG_DIR / "sites.yaml"


def load_sites_config():
    import yaml
    with open(SITES_FILE) as f:
        return yaml.safe_load(f)['sites']


def load_filters_config():
    import yaml
    if not FILTERS_FILE.exists():
        return []
    with open(FILTERS_FILE) as f:
        data = yaml.safe_load(f)
        return data.get('filters', [])


def save_filters_config(filters: list[dict]):
    import yaml
    with open(FILTERS_FILE, 'w') as f:
        yaml.dump({'filters': filters}, f, default_flow_style=False, sort_keys=False)


def get_scraper_for_cli(site_type: str, domain: str):
    """Get scraper instance for CLI commands."""
    scrapers = {
        'tiendanube': TiendaNubeScraper,
        'shopify': ShopifyScraper,
        'woocommerce': WooCommerceScraper,
        'generic_jsonld': GenericJsonLdScraper,
    }
    scraper_class = scrapers.get(site_type)
    if not scraper_class:
        return None
    return scraper_class(domain)


@app.command()
def add(
    query: str = typer.Argument(..., help="Search query (required words)"),
    max_price: int = typer.Option(..., "--max-price", "-p", help="Max price in cents (e.g. 12000000 = $120,000)"),
    sites: str = typer.Option(..., "--sites", "-s", help="Comma-separated site specs (e.g. tiendanube:shop1,tiendanube:shop2)"),
    schedule: str = typer.Option("0 */2 * * *", "--schedule", "-c", help="Cron schedule (UTC)"),
    rule_id: Optional[str] = typer.Option(None, "--id", help="Custom rule ID (auto-generated if not provided)"),
    synonyms: str = typer.Option("", "--synonyms", help="Comma-separated synonyms"),
    exclude: str = typer.Option("", "--exclude", help="Comma-separated exclude words"),
    min_discount: Optional[int] = typer.Option(None, "--min-discount", help="Minimum discount percentage"),
    fuzzy: bool = typer.Option(False, "--fuzzy", help="Enable fuzzy matching"),
):
    """Add a new filter rule."""
    import re
    if rule_id is None:
        base = re.sub(r'[^a-z0-9]+', '-', query.lower().strip())[:50].strip('-')
        rule_id = base
        counter = 1
        existing = {r['id'] for r in load_filters_config()}
        while rule_id in existing:
            rule_id = f"{base}-{counter}"
            counter += 1

    site_list = [s.strip() for s in sites.split(',') if s.strip()]
    for spec in site_list:
        site_type, _ = parse_site_spec(spec)
        if site_type not in ['tiendanube', 'shopify', 'woocommerce', 'shein']:
            console.print(f"[red]Invalid site type: {site_type}[/red]")
            raise typer.Exit(1)

    rule_data = {
        'id': rule_id,
        'query': query,
        'synonyms': [s.strip() for s in synonyms.split(',') if s.strip()],
        'exclude': [e.strip() for e in exclude.split(',') if e.strip()],
        'max_price': max_price,
        'min_discount_pct': min_discount,
        'sites': site_list,
        'schedule': schedule,
        'active': True,
        'fuzzy': fuzzy,
        'attrs': {},
    }

    rule = FilterRule(**rule_data)
    storage.upsert_filter_rule(rule)

    filters = load_filters_config()
    filters.append(rule_data)
    save_filters_config(filters)

    if scheduler.scheduler.running:
        scheduler.add_or_update_rule(rule)

    console.print(Panel(f"[green]+ Rule created:[/green] {rule_id}", title="Success"))
    console.print(f"  Query: {query}")
    console.print(f"  Max price: ${max_price/100:,.0f}")
    console.print(f"  Sites: {', '.join(site_list)}")
    console.print(f"  Schedule: {schedule}")


@app.command()
def list():
    """List all filter rules."""
    filters = load_filters_config()
    if not filters:
        console.print("[yellow]No rules configured.[/yellow]")
        return

    table = Table(title="Filter Rules")
    table.add_column("ID", style="cyan")
    table.add_column("Query", style="white")
    table.add_column("Max Price", justify="right", style="green")
    table.add_column("Min Discount", justify="right", style="yellow")
    table.add_column("Sites", style="blue")
    table.add_column("Schedule", style="magenta")
    table.add_column("Active", justify="center")

    for f in filters:
        table.add_row(
            f['id'],
            f['query'],
            f"${f['max_price']/100:,.0f}",
            f"{f.get('min_discount_pct', '-')}%" if f.get('min_discount_pct') else "-",
            ", ".join(f['sites']),
            f['schedule'],
            "+" if f['active'] else "-",
        )
    console.print(table)


@app.command()
def remove(rule_id: str = typer.Argument(..., help="Rule ID to remove")):
    """Remove a filter rule."""
    filters = load_filters_config()
    filters = [f for f in filters if f['id'] != rule_id]
    save_filters_config(filters)
    storage.delete_filter_rule(rule_id)
    scheduler.remove_rule(rule_id)
    console.print(f"[green]+ Rule removed:[/green] {rule_id}")


@app.command()
def test(
    query: str = typer.Argument(..., help="Search query to test"),
    sites: str = typer.Option("", "--sites", "-s", help="Comma-separated site specs"),
    max_price: int = typer.Option(10000000, "--max-price", "-p", help="Max price in cents"),
    max_pages: int = typer.Option(3, "--max-pages", help="Max pages to scrape per site"),
    dry_run: bool = typer.Option(True, "--dry-run/--no-dry-run", help="Don't save results"),
):
    """Test a query against sites without saving."""
    site_list = [s.strip() for s in sites.split(',') if s.strip()] if sites else []
    if not site_list:
        site_list = ["tiendanube:foreverbstrd.com", "tiendanube:pennyskt.com.ar", "tiendanube:ticaclub.com.ar", "tiendanube:deserveurban.com"]

    rule = FilterRule(
        id="test-rule",
        query=query,
        max_price=max_price,
        sites=site_list,
        schedule="0 */2 * * *",
        active=True,
    )

    console.print(f"[bold]Testing query:[/bold] {query}")
    console.print(f"[bold]Sites:[/bold] {', '.join(site_list)}")
    console.print(f"[bold]Max price:[/bold] ${max_price/100:,.0f}")
    console.print(f"[bold]Max pages:[/bold] {max_pages}")
    console.print()

    all_matches = []

    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), console=console) as progress:
        for spec in site_list:
            site_type, domain = parse_site_spec(spec)
            
            scraper = get_scraper_for_cli(site_type, domain)
            if not scraper:
                console.print(f"[yellow]Skipping {spec} (site type '{site_type}' not implemented)[/yellow]")
                continue

            task = progress.add_task(f"Scraping {site_type}:{domain}...", total=None)
            try:
                products_data = scraper.search(query, max_pages=max_pages)
                progress.update(task, description=f"  Found {len(products_data)} products")
                for pdata in products_data:
                    product = Product(**pdata)
                    result = matching_engine.match(product, rule)
                    if result.matched:
                        all_matches.append(result)
            except Exception as e:
                progress.update(task, description=f"  [red]Error: {e}[/red]")
            progress.remove_task(task)

    if not all_matches:
        console.print("[yellow]No matches found.[/yellow]")
        return

    table = Table(title=f"Matches for '{query}' ({len(all_matches)} found)")
    table.add_column("Title", style="white", max_width=40)
    table.add_column("Price", justify="right", style="green")
    table.add_column("Discount", justify="right", style="yellow")
    table.add_column("Site", style="blue")
    table.add_column("Score", justify="right", style="magenta")
    table.add_column("Layers", style="cyan")

    for m in sorted(all_matches, key=lambda x: -x.match_score):
        p = m.product
        table.add_row(
            p.title[:40],
            f"${p.price_cents/100:,.0f}",
            f"{p.discount_pct}%" if p.discount_pct else "-",
            f"{p.site_name}:{p.site_subdomain}",
            f"{m.match_score:.0%}",
            ", ".join(m.matched_layers),
        )
    console.print(table)


@app.command()
def watchlist_add(
    url: str = typer.Argument(..., help="Product URL to watch"),
    rule_id: str = typer.Option(..., "--rule", "-r", help="Rule ID to associate"),
):
    """Add a product to watchlist for restock alerts."""
    rule = storage.get_filter_rule(rule_id)
    if not rule:
        console.print(f"[red]Rule not found: {rule_id}[/red]")
        raise typer.Exit(1)

    item = WatchlistItem(url=url, rule_id=rule_id)
    storage.upsert_watchlist_item(item)
    console.print(f"[green]+ Added to watchlist:[/green] {url}")


@app.command()
def watchlist_list():
    """List watchlist items."""
    items = storage.get_watchlist_items()
    if not items:
        console.print("[yellow]Watchlist empty.[/yellow]")
        return

    table = Table(title="Watchlist")
    table.add_column("URL", style="white", max_width=50)
    table.add_column("Rule ID", style="cyan")
    table.add_column("Last Status", style="green")
    table.add_column("Last Checked", style="magenta")
    table.add_column("Notify", justify="center")

    for item in items:
        table.add_row(
            item.url[:50],
            item.rule_id,
            item.last_status,
            item.last_checked.strftime("%Y-%m-%d %H:%M") if item.last_checked else "Never",
            "+" if item.notify_on_restock else "-",
        )
    console.print(table)


@app.command()
def watchlist_remove(url: str = typer.Argument(..., help="Product URL to remove")):
    """Remove a product from watchlist."""
    if storage.remove_watchlist_item(url):
        console.print(f"[green]+ Removed from watchlist:[/green] {url}")
    else:
        console.print(f"[yellow]Not found in watchlist:[/yellow] {url}")


@app.command()
def products(
    site: Optional[str] = typer.Option(None, "--site", help="Filter by site name"),
    limit: int = typer.Option(50, "--limit", "-l", help="Max results"),
    days: int = typer.Option(30, "--days", "-d", help="Show products from last N days"),
):
    """List products in database."""
    from sqlalchemy import select, func
    from .core.storage import ProductORM
    from datetime import datetime, timedelta

    cutoff = datetime.utcnow() - timedelta(days=days)
    
    with storage.session() as s:
        stmt = select(ProductORM).where(ProductORM.scraped_at >= cutoff).order_by(ProductORM.scraped_at.desc()).limit(limit)
        if site:
            stmt = stmt.where(ProductORM.site_name == site)
        products = s.execute(stmt).scalars().all()

    if not products:
        console.print("[yellow]No products found.[/yellow]")
        return

    table = Table(title=f"Products (last {days} days, limit {limit})")
    table.add_column("Title", style="white", max_width=40)
    table.add_column("Price", justify="right", style="green")
    table.add_column("Orig. Price", justify="right", style="yellow")
    table.add_column("Disc.", justify="right", style="red")
    table.add_column("Avail.", style="blue")
    table.add_column("Site", style="magenta")
    table.add_column("Scraped", style="cyan")

    for p in products:
        orig = f"${p.original_price_cents/100:,.0f}" if p.original_price_cents else "-"
        disc = f"{p.discount_pct}%" if p.discount_pct else "-"
        table.add_row(
            p.title[:40],
            f"${p.price_cents/100:,.0f}",
            orig,
            disc,
            p.availability,
            f"{p.site_name}:{p.site_subdomain or ''}",
            p.scraped_at.strftime("%m-%d %H:%M"),
        )
    console.print(table)


@app.command()
def stats():
    """Show database statistics."""
    from sqlalchemy import select, func
    from .core.storage import ProductORM, PriceHistoryORM, FilterRuleORM, WatchlistORM, KnownProductORM
    from datetime import datetime, timedelta

    with storage.session() as s:
        total_products = s.execute(select(func.count(ProductORM.id))).scalar()
        total_price_history = s.execute(select(func.count(PriceHistoryORM.id))).scalar()
        total_rules = s.execute(select(func.count(FilterRuleORM.id))).scalar()
        active_rules = s.execute(select(func.count(FilterRuleORM.id)).where(FilterRuleORM.active == True)).scalar()
        total_watchlist = s.execute(select(func.count(WatchlistORM.id))).scalar()
        total_known = s.execute(select(func.count(KnownProductORM.id))).scalar()
        
        # Products by site
        site_stats = s.execute(
            select(ProductORM.site_name, func.count(ProductORM.id))
            .group_by(ProductORM.site_name)
        ).all()
        
        # Recent products (last 24h)
        recent = s.execute(
            select(func.count(ProductORM.id))
            .where(ProductORM.scraped_at >= datetime.utcnow() - timedelta(hours=24))
        ).scalar()

    table = Table(title="DealHunter Statistics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", justify="right", style="green")

    table.add_row("Total Products", str(total_products))
    table.add_row("Products (24h)", str(recent))
    table.add_row("Price History Entries", str(total_price_history))
    table.add_row("Total Rules", str(total_rules))
    table.add_row("Active Rules", str(active_rules))
    table.add_row("Watchlist Items", str(total_watchlist))
    table.add_row("Known Products", str(total_known))
    console.print(table)

    if site_stats:
        site_table = Table(title="Products by Site")
        site_table.add_column("Site", style="cyan")
        site_table.add_column("Count", justify="right", style="green")
        for site, count in site_stats:
            site_table.add_row(site, str(count))
        console.print(site_table)


@app.command()
def clean(
    days: int = typer.Option(90, "--days", "-d", help="Delete products older than N days"),
    dry_run: bool = typer.Option(True, "--dry-run/--no-dry-run", help="Show what would be deleted"),
):
    """Clean old products and price history."""
    from sqlalchemy import select, delete
    from .core.storage import ProductORM, PriceHistoryORM
    from datetime import datetime, timedelta

    cutoff = datetime.utcnow() - timedelta(days=days)

    with storage.session() as s:
        # Count products to delete
        old_products = s.execute(
            select(ProductORM.id).where(ProductORM.scraped_at < cutoff)
        ).scalars().all()
        
        old_price_history = s.execute(
            select(PriceHistoryORM.id).where(PriceHistoryORM.checked_at < cutoff)
        ).scalars().all()

    console.print(f"Products older than {days} days: {len(old_products)}")
    console.print(f"Price history older than {days} days: {len(old_price_history)}")

    if dry_run:
        console.print("[yellow]Dry run - no changes made.[/yellow]")
        return

    if not old_products and not old_price_history:
        console.print("[green]Nothing to clean.[/green]")
        return

    confirm = typer.confirm(f"Delete {len(old_products)} products and {len(old_price_history)} price history entries?")
    if not confirm:
        console.print("Cancelled.")
        return

    with storage.session() as s:
        if old_products:
            s.execute(delete(ProductORM).where(ProductORM.id.in_(old_products)))
        if old_price_history:
            s.execute(delete(PriceHistoryORM).where(PriceHistoryORM.id.in_(old_price_history)))

    console.print(f"[green]Deleted {len(old_products)} products and {len(old_price_history)} price history entries.[/green]")


@app.command()
def validate_config():
    """Validate configuration files."""
    import yaml
    errors = []

    if not SITES_FILE.exists():
        errors.append(f"Missing {SITES_FILE}")
    else:
        try:
            with open(SITES_FILE) as f:
                yaml.safe_load(f)
        except Exception as e:
            errors.append(f"Invalid sites.yaml: {e}")

    if FILTERS_FILE.exists():
        try:
            with open(FILTERS_FILE) as f:
                data = yaml.safe_load(f)
                for f in data.get('filters', []):
                    FilterRule(**f)
        except Exception as e:
            errors.append(f"Invalid filters.yaml: {e}")

    if errors:
        for err in errors:
            console.print(f"[red]✗ {err}[/red]")
        raise typer.Exit(1)

    console.print("[green]OK All configuration files valid[/green]")


@app.command()
def run_once(
    rule_id: Optional[str] = typer.Option(None, "--rule", "-r", help="Run specific rule (default: all active)"),
):
    """Run scraper once for a rule or all active rules."""
    from .main import run_rule

    def orm_to_pydantic(rule_orm):
        return FilterRulePydantic(
            id=rule_orm.rule_id,
            query=rule_orm.query,
            synonyms=rule_orm.synonyms,
            exclude=rule_orm.exclude,
            max_price=rule_orm.max_price,
            min_discount_pct=rule_orm.min_discount_pct,
            sites=rule_orm.sites,
            schedule=rule_orm.schedule,
            active=rule_orm.active,
            fuzzy=rule_orm.fuzzy,
            attrs=rule_orm.attrs,
        )

    if rule_id:
        rule_orm = storage.get_filter_rule(rule_id)
        if not rule_orm:
            console.print(f"[red]Rule not found: {rule_id}[/red]")
            raise typer.Exit(1)
        rules = [orm_to_pydantic(rule_orm)]
    else:
        rules_orm = storage.get_active_filter_rules()
        rules = [orm_to_pydantic(r) for r in rules_orm]

    if not rules:
        console.print("[yellow]No active rules to run.[/yellow]")
        return

    for rule in rules:
        console.print(f"[bold]Running rule:[/bold] {rule.id}")
        run_rule(rule, console)
        console.print()


if __name__ == "__main__":
    app()