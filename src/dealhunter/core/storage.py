from contextlib import contextmanager
from datetime import datetime
from typing import Optional
from sqlalchemy import (
    create_engine, Column, Integer, String, DateTime, Text, Boolean, Float,
    UniqueConstraint, Index, ForeignKey, select, func
)
from sqlalchemy.orm import declarative_base, sessionmaker, Session, relationship
from sqlalchemy import JSON
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

import os
from .models import (Product, FilterRule, SearchConfig, WatchlistItem, PriceHistoryEntry,
    Availability, Store, RunRecord, MatchResult, SearchStatus, StoreType, RunTrigger, Condition)

Base = declarative_base()


class ProductORM(Base):
    __tablename__ = 'products'
    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(2048), nullable=False, unique=True)
    canonical_url = Column(String(2048), nullable=False, unique=True, index=True)
    title = Column(String(500), nullable=False)
    price_cents = Column(Integer, nullable=False)
    original_price_cents = Column(Integer, nullable=True)
    discount_pct = Column(Integer, nullable=True)
    currency = Column(String(3), default='ARS')
    availability = Column(String(30), default='Unknown')
    image_url = Column(String(2048), nullable=True)
    brand = Column(String(100), nullable=True)
    description = Column(Text, nullable=True)
    sku = Column(String(100), nullable=True)
    site_name = Column(String(50), nullable=False)
    site_subdomain = Column(String(100), nullable=True)
    scraped_at = Column(DateTime, default=datetime.utcnow)
    first_seen = Column(DateTime, default=datetime.utcnow)
    last_seen = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    price_history = relationship('PriceHistoryORM', back_populates='product', cascade='all, delete-orphan')


class PriceHistoryORM(Base):
    __tablename__ = 'price_history'
    id = Column(Integer, primary_key=True, autoincrement=True)
    product_id = Column(Integer, ForeignKey('products.id', ondelete='CASCADE'), nullable=False, index=True)
    price_cents = Column(Integer, nullable=False)
    original_price_cents = Column(Integer, nullable=True)
    availability = Column(String(30), nullable=False)
    checked_at = Column(DateTime, default=datetime.utcnow, index=True)

    product = relationship('ProductORM', back_populates='price_history')


class SearchConfigORM(Base):
    __tablename__ = 'search_configs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    rule_id = Column(String(100), nullable=False, unique=True, index=True)
    name = Column(String(200), default='')
    query = Column(String(200), nullable=False)
    synonyms = Column(JSON, default=list)
    exclude = Column(JSON, default=list)
    max_price = Column(Integer, nullable=True)
    min_price = Column(Integer, nullable=True)
    min_discount_pct = Column(Integer, nullable=True)
    shipping_to_mendoza = Column(Boolean, default=True)
    condition = Column(String(20), default='ANY')
    sizes = Column(JSON, nullable=True)
    brands = Column(JSON, nullable=True)
    sites = Column(JSON, default=list)
    store_ids = Column(JSON, nullable=True)
    schedule = Column(String(50), default='0 */2 * * *')
    timezone = Column(String(50), default='America/Argentina/Buenos_Aires')
    active = Column(Boolean, default=True)
    status = Column(String(20), default='ACTIVE')
    fuzzy = Column(Boolean, default=False)
    attrs = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    last_run = Column(DateTime, nullable=True)
    next_run = Column(DateTime, nullable=True)
    total_matches = Column(Integer, default=0)
    total_notifications = Column(Integer, default=0)


FilterRuleORM = SearchConfigORM


class StoreORM(Base):
    __tablename__ = 'stores'
    id = Column(Integer, primary_key=True, autoincrement=True)
    store_id = Column(String(100), nullable=False, unique=True, index=True)
    name = Column(String(200), nullable=False)
    type = Column(String(30), nullable=False)
    domain = Column(String(200), nullable=False)
    base_url = Column(String(500), nullable=False)
    active = Column(Boolean, default=True)
    rate_limit = Column(Float, default=2.0)
    config = Column(JSON, default=dict)
    last_scraped = Column(DateTime, nullable=True)
    error_count = Column(Integer, default=0)


class RunORM(Base):
    __tablename__ = 'runs'
    id = Column(Integer, primary_key=True, autoincrement=True)
    run_id = Column(String(100), nullable=False, unique=True, index=True)
    search_config_id = Column(String(100), nullable=False, index=True)
    triggered_at = Column(DateTime, default=datetime.utcnow, index=True)
    trigger_type = Column(String(20), default='MANUAL')
    stores_scraped = Column(Integer, default=0)
    products_found = Column(Integer, default=0)
    matches_found = Column(Integer, default=0)
    matches_new = Column(Integer, default=0)
    duration_seconds = Column(__import__('sqlalchemy').Float, default=0.0)
    errors = Column(JSON, default=list)


class MatchORM(Base):
    __tablename__ = 'matches'
    id = Column(Integer, primary_key=True, autoincrement=True)
    search_config_id = Column(String(100), nullable=False, index=True)
    store_id = Column(String(100), nullable=True, index=True)
    product_url = Column(String(2048), nullable=False)
    title = Column(String(500), nullable=False)
    price_cents = Column(Integer, nullable=False)
    original_price_cents = Column(Integer, nullable=True)
    discount_pct = Column(Integer, nullable=True)
    currency = Column(String(3), default='ARS')
    availability = Column(String(30), default='Unknown')
    image_url = Column(String(2048), nullable=True)
    brand = Column(String(100), nullable=True)
    notified = Column(Boolean, default=False)
    notified_at = Column(DateTime, nullable=True)
    matched_at = Column(DateTime, default=datetime.utcnow, index=True)
    match_score = Column(__import__('sqlalchemy').Float, default=0.0)
    matched_layers = Column(JSON, default=list)



class WatchlistORM(Base):
    __tablename__ = 'watchlist'
    id = Column(Integer, primary_key=True, autoincrement=True)
    url = Column(String(2048), nullable=False, unique=True)
    canonical_url = Column(String(2048), nullable=False, unique=True, index=True)
    rule_id = Column(String(100), ForeignKey('search_configs.rule_id'), nullable=False, index=True)
    last_status = Column(String(30), default='Unknown')
    last_checked = Column(DateTime, nullable=True)
    notify_on_restock = Column(Boolean, default=True)
    added_at = Column(DateTime, default=datetime.utcnow)


class KnownProductORM(Base):
    __tablename__ = 'known_products'
    id = Column(Integer, primary_key=True, autoincrement=True)
    site_name = Column(String(50), nullable=False, index=True)
    url = Column(String(2048), nullable=False)
    canonical_url = Column(String(2048), nullable=False, unique=True, index=True)
    first_seen = Column(DateTime, default=datetime.utcnow, index=True)


Index('idx_products_site_scraped', ProductORM.site_name, ProductORM.scraped_at)
Index('idx_price_history_product_checked', PriceHistoryORM.product_id, PriceHistoryORM.checked_at)


def canonicalize_url(url: str) -> str:
    parsed = urlparse(url)
    query = parse_qs(parsed.query)
    tracking = {k for k in query if k.startswith(('utm_', 'fbclid', 'gclid', 'ref', 'source', 'aff'))}
    for k in tracking:
        del query[k]
    new_query = urlencode(query, doseq=True)
    return urlunparse(parsed._replace(query=new_query))


class Storage:
    def __init__(self, db_path: str = None):
        db_url = os.getenv("DATABASE_URL")
        if db_url:
            if db_url.startswith("postgres://"):
                db_url = db_url.replace("postgres://", "postgresql://", 1)
            if db_url.startswith("postgresql://"):
                db_url = db_url.replace("postgresql://", "postgresql+psycopg2://", 1)
            self.engine = create_engine(db_url, pool_pre_ping=True, future=True)
        else:
            if db_path is None:
                db_path = os.getenv("DEALHUNTER_DB_PATH", "data/deals.db")
            self.engine = create_engine(f"sqlite:///{db_path}", echo=False, future=True)
        Base.metadata.create_all(self.engine)
        self._migrate_max_price_nullable()
        self.Session = sessionmaker(bind=self.engine, class_=Session, expire_on_commit=False)

    def _migrate_max_price_nullable(self):
        from sqlalchemy import text
        if self.engine.dialect.name != "sqlite":
            return
        try:
            with self.engine.begin() as conn:
                info = conn.execute(text("PRAGMA table_info(search_configs)")).fetchall()
                if not info:
                    return
                notnull = {row[1]: row[3] for row in info}
                if not notnull.get('max_price', 0):
                    return
                conn.execute(text("PRAGMA foreign_keys=OFF"))
                conn.execute(text("""CREATE TABLE search_configs_new (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    rule_id VARCHAR(100) NOT NULL UNIQUE,
                    name VARCHAR(200) DEFAULT '',
                    query VARCHAR(200) NOT NULL,
                    synonyms JSON DEFAULT '[]',
                    exclude JSON DEFAULT '[]',
                    max_price INTEGER,
                    min_price INTEGER,
                    min_discount_pct INTEGER,
                    shipping_to_mendoza BOOLEAN DEFAULT 1,
                    condition VARCHAR(20) DEFAULT 'ANY',
                    sizes JSON,
                    brands JSON,
                    sites JSON DEFAULT '[]',
                    store_ids JSON,
                    schedule VARCHAR(50) DEFAULT '0 */2 * * *',
                    timezone VARCHAR(50) DEFAULT 'America/Argentina/Buenos_Aires',
                    active BOOLEAN DEFAULT 1,
                    status VARCHAR(20) DEFAULT 'ACTIVE',
                    fuzzy BOOLEAN DEFAULT 0,
                    attrs JSON DEFAULT '{}',
                    created_at DATETIME,
                    updated_at DATETIME,
                    last_run DATETIME,
                    next_run DATETIME,
                    total_matches INTEGER DEFAULT 0,
                    total_notifications INTEGER DEFAULT 0
                )"""))
                conn.execute(text("""INSERT INTO search_configs_new (id, rule_id, name, query, synonyms, exclude, max_price, min_price, min_discount_pct, shipping_to_mendoza, condition, sizes, brands, sites, store_ids, schedule, timezone, active, status, fuzzy, attrs, created_at, updated_at, last_run, next_run, total_matches, total_notifications)
                    SELECT id, rule_id, name, query, synonyms, exclude, max_price, min_price, min_discount_pct, shipping_to_mendoza, condition, sizes, brands, sites, store_ids, schedule, timezone, active, status, fuzzy, attrs, created_at, updated_at, last_run, next_run, total_matches, total_notifications FROM search_configs"""))
                conn.execute(text("DROP TABLE search_configs"))
                conn.execute(text("ALTER TABLE search_configs_new RENAME TO search_configs"))
        except Exception:
            pass

    @contextmanager
    def session(self) -> Session:
        session = self.Session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def upsert_product(self, product: Product) -> ProductORM:
        canon = canonicalize_url(str(product.url))
        with self.session() as s:
            existing = s.execute(
                select(ProductORM).where(ProductORM.canonical_url == canon)
            ).scalar_one_or_none()

            now = datetime.utcnow()
            if existing:
                existing.url = str(product.url)
                existing.title = product.title
                existing.price_cents = product.price_cents
                existing.original_price_cents = product.original_price_cents
                existing.discount_pct = product.discount_pct
                existing.currency = product.currency
                existing.availability = product.availability.value
                existing.image_url = str(product.image_url) if product.image_url else None
                existing.brand = product.brand
                existing.description = product.description
                existing.sku = product.sku
                existing.site_name = product.site_name
                existing.site_subdomain = product.site_subdomain
                existing.last_seen = now
                existing.scraped_at = product.scraped_at

                price_changed = existing.price_cents != product.price_cents
                if price_changed or existing.availability != product.availability.value:
                    s.add(PriceHistoryORM(
                        product_id=existing.id,
                        price_cents=product.price_cents,
                        original_price_cents=product.original_price_cents,
                        availability=product.availability.value,
                        checked_at=now
                    ))
                product_orm = existing
            else:
                product_orm = ProductORM(
                    url=str(product.url),
                    canonical_url=canon,
                    title=product.title,
                    price_cents=product.price_cents,
                    original_price_cents=product.original_price_cents,
                    discount_pct=product.discount_pct,
                    currency=product.currency,
                    availability=product.availability.value,
                    image_url=str(product.image_url) if product.image_url else None,
                    brand=product.brand,
                    description=product.description,
                    sku=product.sku,
                    site_name=product.site_name,
                    site_subdomain=product.site_subdomain,
                    scraped_at=product.scraped_at,
                    first_seen=now,
                )
                s.add(product_orm)
                s.flush()
                s.add(PriceHistoryORM(
                    product_id=product_orm.id,
                    price_cents=product.price_cents,
                    original_price_cents=product.original_price_cents,
                    availability=product.availability.value,
                    checked_at=now
                ))
            return product_orm

    def get_product_by_url(self, url: str) -> Optional[ProductORM]:
        canon = canonicalize_url(url)
        with self.session() as s:
            return s.execute(
                select(ProductORM).where(ProductORM.canonical_url == canon)
            ).scalar_one_or_none()

    def get_products_by_site(self, site_name: str, limit: int = 100) -> list[ProductORM]:
        with self.session() as s:
            return list(s.execute(
                select(ProductORM)
                .where(ProductORM.site_name == site_name)
                .order_by(ProductORM.scraped_at.desc())
                .limit(limit)
            ).scalars().all())

    def get_price_history(self, product_id: int, limit: int = 50) -> list[PriceHistoryORM]:
        with self.session() as s:
            return list(s.execute(
                select(PriceHistoryORM)
                .where(PriceHistoryORM.product_id == product_id)
                .order_by(PriceHistoryORM.checked_at.desc())
                .limit(limit)
            ).scalars().all())

    def upsert_filter_rule(self, rule: FilterRule) -> FilterRuleORM:
        with self.session() as s:
            existing = s.execute(
                select(FilterRuleORM).where(FilterRuleORM.rule_id == rule.id)
            ).scalar_one_or_none()

            now = datetime.utcnow()
            if existing:
                existing.query = rule.query
                existing.synonyms = rule.synonyms
                existing.exclude = rule.exclude
                existing.max_price = rule.max_price
                existing.min_discount_pct = rule.min_discount_pct
                existing.sites = rule.sites
                existing.schedule = rule.schedule
                existing.active = rule.active
                existing.fuzzy = rule.fuzzy
                existing.attrs = rule.attrs
                existing.updated_at = now
            else:
                existing = FilterRuleORM(
                    rule_id=rule.id,
                    query=rule.query,
                    synonyms=rule.synonyms,
                    exclude=rule.exclude,
                    max_price=rule.max_price,
                    min_discount_pct=rule.min_discount_pct,
                    sites=rule.sites,
                    schedule=rule.schedule,
                    active=rule.active,
                    fuzzy=rule.fuzzy,
                    attrs=rule.attrs,
                )
                s.add(existing)
            return existing

    def get_filter_rule(self, rule_id: str) -> Optional[FilterRuleORM]:
        with self.session() as s:
            return s.execute(
                select(FilterRuleORM).where(FilterRuleORM.rule_id == rule_id)
            ).scalar_one_or_none()

    def get_active_filter_rules(self) -> list[FilterRuleORM]:
        with self.session() as s:
            return list(s.execute(
                select(FilterRuleORM).where(FilterRuleORM.active == True)
            ).scalars().all())

    def delete_filter_rule(self, rule_id: str) -> bool:
        with self.session() as s:
            rule = s.execute(
                select(FilterRuleORM).where(FilterRuleORM.rule_id == rule_id)
            ).scalar_one_or_none()
            if rule:
                s.delete(rule)
                return True
            return False

    def upsert_watchlist_item(self, item: WatchlistItem) -> WatchlistORM:
        canon = canonicalize_url(str(item.url))
        with self.session() as s:
            existing = s.execute(
                select(WatchlistORM).where(WatchlistORM.canonical_url == canon)
            ).scalar_one_or_none()

            if existing:
                existing.rule_id = item.rule_id
                existing.last_status = item.last_status.value
                existing.last_checked = item.last_checked
                existing.notify_on_restock = item.notify_on_restock
            else:
                existing = WatchlistORM(
                    url=str(item.url),
                    canonical_url=canon,
                    rule_id=item.rule_id,
                    last_status=item.last_status.value,
                    last_checked=item.last_checked,
                    notify_on_restock=item.notify_on_restock,
                )
                s.add(existing)
            return existing

    def get_watchlist_items(self, rule_id: Optional[str] = None) -> list[WatchlistORM]:
        with self.session() as s:
            stmt = select(WatchlistORM)
            if rule_id:
                stmt = stmt.where(WatchlistORM.rule_id == rule_id)
            return list(s.execute(stmt).scalars().all())

    def remove_watchlist_item(self, url: str) -> bool:
        canon = canonicalize_url(url)
        with self.session() as s:
            item = s.execute(
                select(WatchlistORM).where(WatchlistORM.canonical_url == canon)
            ).scalar_one_or_none()
            if item:
                s.delete(item)
                return True
            return False

    def upsert_known_product(self, site_name: str, url: str) -> KnownProductORM:
        canon = canonicalize_url(url)
        with self.session() as s:
            existing = s.execute(
                select(KnownProductORM).where(KnownProductORM.canonical_url == canon)
            ).scalar_one_or_none()
            if not existing:
                existing = KnownProductORM(
                    site_name=site_name,
                    url=url,
                    canonical_url=canon,
                )
                s.add(existing)
            return existing

    def is_known_product(self, site_name: str, url: str) -> bool:
        canon = canonicalize_url(url)
        with self.session() as s:
            return s.execute(
                select(KnownProductORM.id)
                .where(KnownProductORM.site_name == site_name, KnownProductORM.canonical_url == canon)
            ).scalar_one_or_none() is not None

    def get_new_products_for_site(self, site_name: str, urls: list[str]) -> list[str]:
        canons = [canonicalize_url(u) for u in urls]
        with self.session() as s:
            known = set(row[0] for row in s.execute(
                select(KnownProductORM.canonical_url)
                .where(KnownProductORM.site_name == site_name, KnownProductORM.canonical_url.in_(canons))
            ).all())
        return [u for u, c in zip(urls, canons) if c not in known]


    # --- SearchConfig (alias of filter rules) ---
    def upsert_search_config(self, config):
        with self.session() as s:
            existing = s.execute(
                select(SearchConfigORM).where(SearchConfigORM.rule_id == config.id)
            ).scalar_one_or_none()
            now = datetime.utcnow()
            if existing:
                existing.name = getattr(config, 'name', None) or config.id
                existing.query = config.query
                existing.synonyms = config.synonyms
                existing.exclude = config.exclude
                existing.max_price = config.max_price
                existing.min_price = getattr(config, 'min_price', None)
                existing.min_discount_pct = config.min_discount_pct
                existing.shipping_to_mendoza = getattr(config, 'shipping_to_mendoza', True)
                existing.condition = (config.condition.value if hasattr(config.condition,'value') else str(config.condition)) if hasattr(config,'condition') else 'ANY'
                existing.sizes = getattr(config, 'sizes', None)
                existing.brands = getattr(config, 'brands', None)
                existing.sites = getattr(config, 'sites', []) or []
                existing.store_ids = getattr(config, 'store_ids', None)
                existing.schedule = getattr(config, 'schedule_cron', None) or getattr(config, 'schedule', '0 */2 * * *')
                existing.timezone = getattr(config, 'timezone', 'America/Argentina/Buenos_Aires')
                existing.active = config.active
                existing.status = (config.status.value if hasattr(config.status,'value') else str(config.status)) if hasattr(config,'status') else 'ACTIVE'
                existing.fuzzy = getattr(config, 'fuzzy', False)
                existing.attrs = getattr(config, 'attrs', {}) or {}
                existing.updated_at = now
                existing.last_run = getattr(config, 'last_run', None)
                existing.next_run = getattr(config, 'next_run', None)
                existing.total_matches = getattr(config, 'total_matches', 0) or 0
                existing.total_notifications = getattr(config, 'total_notifications', 0) or 0
            else:
                existing = SearchConfigORM(
                    rule_id=config.id,
                    name=getattr(config, 'name', None) or config.id,
                    query=config.query,
                    synonyms=config.synonyms,
                    exclude=config.exclude,
                    max_price=config.max_price,
                    min_price=getattr(config, 'min_price', None),
                    min_discount_pct=config.min_discount_pct,
                    shipping_to_mendoza=getattr(config, 'shipping_to_mendoza', True),
                    condition=(config.condition.value if hasattr(config.condition,'value') else str(config.condition)) if hasattr(config,'condition') else 'ANY',
                    sizes=getattr(config, 'sizes', None),
                    brands=getattr(config, 'brands', None),
                    sites=getattr(config, 'sites', []) or [],
                    store_ids=getattr(config, 'store_ids', None),
                    schedule=getattr(config, 'schedule_cron', None) or getattr(config, 'schedule', '0 */2 * * *'),
                    timezone=getattr(config, 'timezone', 'America/Argentina/Buenos_Aires'),
                    active=config.active,
                    status=(config.status.value if hasattr(config.status,'value') else str(config.status)) if hasattr(config,'status') else 'ACTIVE',
                    fuzzy=getattr(config, 'fuzzy', False),
                    attrs=getattr(config, 'attrs', {}) or {},
                    created_at=getattr(config, 'created_at', None) or now,
                    updated_at=getattr(config, 'updated_at', None) or now,
                    last_run=getattr(config, 'last_run', None),
                    next_run=getattr(config, 'next_run', None),
                    total_matches=getattr(config, 'total_matches', 0) or 0,
                    total_notifications=getattr(config, 'total_notifications', 0) or 0,
                )
                s.add(existing)
            return existing

    def get_search_config(self, config_id):
        with self.session() as s:
            return s.execute(
                select(SearchConfigORM).where(SearchConfigORM.rule_id == config_id)
            ).scalar_one_or_none()

    def get_search_configs(self, active_only=False, status=None):
        with self.session() as s:
            stmt = select(SearchConfigORM)
            if active_only:
                stmt = stmt.where(SearchConfigORM.active == True)
            if status:
                stmt = stmt.where(SearchConfigORM.status == status)
            return list(s.execute(stmt).scalars().all())

    def get_active_search_configs(self):
        return self.get_search_configs(active_only=True)

    def delete_search_config(self, config_id):
        with self.session() as s:
            obj = s.execute(
                select(SearchConfigORM).where(SearchConfigORM.rule_id == config_id)
            ).scalar_one_or_none()
            if obj:
                # cascade: remove matches for this config
                s.execute(
                    __import__('sqlalchemy').delete(MatchORM).where(MatchORM.search_config_id == config_id)
                )
                s.delete(obj)
                return True
            return False

    # --- Stores ---
    def upsert_store(self, store):
        with self.session() as s:
            sid = store.id or store.name
            existing = s.execute(
                select(StoreORM).where(StoreORM.store_id == sid)
            ).scalar_one_or_none()
            if existing:
                existing.name = store.name
                existing.type = store.type.value if hasattr(store.type,'value') else str(store.type)
                existing.domain = store.domain
                existing.base_url = store.base_url
                existing.active = store.active
                existing.rate_limit = store.rate_limit
                existing.config = store.config
                existing.last_scraped = store.last_scraped
                existing.error_count = store.error_count
            else:
                existing = StoreORM(
                    store_id=sid,
                    name=store.name,
                    type=store.type.value if hasattr(store.type,'value') else str(store.type),
                    domain=store.domain,
                    base_url=store.base_url,
                    active=store.active,
                    rate_limit=store.rate_limit,
                    config=store.config,
                    last_scraped=store.last_scraped,
                    error_count=store.error_count,
                )
                s.add(existing)
            return existing

    def get_store(self, store_id):
        with self.session() as s:
            return s.execute(
                select(StoreORM).where(StoreORM.store_id == store_id)
            ).scalar_one_or_none()

    def get_stores(self, active_only=False):
        with self.session() as s:
            stmt = select(StoreORM)
            if active_only:
                stmt = stmt.where(StoreORM.active == True)
            return list(s.execute(stmt).scalars().all())

    def delete_store(self, store_id):
        with self.session() as s:
            obj = s.execute(
                select(StoreORM).where(StoreORM.store_id == store_id)
            ).scalar_one_or_none()
            if obj:
                s.delete(obj)
                return True
            return False

    # --- Runs ---
    def create_run(self, run):
        import uuid
        with self.session() as s:
            rid = run.id or str(uuid.uuid4())
            obj = RunORM(
                run_id=rid,
                search_config_id=run.search_config_id,
                triggered_at=run.triggered_at,
                trigger_type=run.trigger_type.value if hasattr(run.trigger_type,'value') else str(run.trigger_type),
                stores_scraped=run.stores_scraped,
                products_found=run.products_found,
                matches_found=run.matches_found,
                matches_new=run.matches_new,
                duration_seconds=run.duration_seconds,
                errors=run.errors,
            )
            s.add(obj)
            return obj

    def get_runs(self, search_config_id=None, limit=50):
        with self.session() as s:
            stmt = select(RunORM).order_by(RunORM.triggered_at.desc()).limit(limit)
            if search_config_id:
                stmt = stmt.where(RunORM.search_config_id == search_config_id)
            return list(s.execute(stmt).scalars().all())

    # --- Matches ---
    def create_match(self, search_config_id, store_id, product, match_score, matched_layers, notified=False):
        with self.session() as s:
            obj = MatchORM(
                search_config_id=search_config_id,
                store_id=store_id,
                product_url=str(product.url),
                title=product.title,
                price_cents=product.price_cents,
                original_price_cents=product.original_price_cents,
                discount_pct=product.discount_pct,
                currency=product.currency,
                availability=product.availability.value if hasattr(product.availability,'value') else str(product.availability),
                image_url=str(product.image_url) if getattr(product,'image_url',None) else None,
                brand=getattr(product,'brand',None),
                notified=notified,
                match_score=match_score,
                matched_layers=matched_layers,
            )
            s.add(obj)
            return obj

    def get_matches(self, config_id=None, store_id=None, since=None, limit=50):
        with self.session() as s:
            stmt = select(MatchORM).order_by(MatchORM.matched_at.desc()).limit(limit)
            if config_id:
                stmt = stmt.where(MatchORM.search_config_id == config_id)
            if store_id:
                stmt = stmt.where(MatchORM.store_id == store_id)
            if since:
                stmt = stmt.where(MatchORM.matched_at >= since)
            return list(s.execute(stmt).scalars().all())

    def delete_matches(self, config_id=None):
        from sqlalchemy import delete as sa_delete
        with self.session() as s:
            stmt = sa_delete(MatchORM)
            if config_id:
                stmt = stmt.where(MatchORM.search_config_id == config_id)
            res = s.execute(stmt)
            return res.rowcount or 0

    def delete_match(self, match_id: int) -> bool:
        with self.session() as s:
            obj = s.get(MatchORM, match_id)
            if obj:
                s.delete(obj)
                return True
            return False

    def orm_to_search_config(self, orm):
        from .models import SearchConfig
        return SearchConfig(
            id=orm.rule_id,
            name=orm.name or orm.rule_id,
            query=orm.query,
            synonyms=orm.synonyms or [],
            exclude=orm.exclude or [],
            max_price=orm.max_price,
            min_price=orm.min_price,
            min_discount_pct=orm.min_discount_pct,
            shipping_to_mendoza=orm.shipping_to_mendoza if orm.shipping_to_mendoza is not None else True,
            condition=orm.condition or 'ANY',
            sizes=orm.sizes,
            brands=orm.brands,
            schedule=orm.schedule or '0 */2 * * *',
            schedule_cron=orm.schedule or '0 */2 * * *',
            timezone=orm.timezone or 'America/Argentina/Buenos_Aires',
            store_ids=orm.store_ids,
            sites=orm.sites or [],
            active=orm.active,
            status=orm.status or 'ACTIVE',
            fuzzy=orm.fuzzy,
            attrs=orm.attrs or {},
            created_at=orm.created_at or datetime.utcnow(),
            updated_at=orm.updated_at or datetime.utcnow(),
            last_run=orm.last_run,
            next_run=orm.next_run,
            total_matches=orm.total_matches or 0,
            total_notifications=orm.total_notifications or 0,
        )

    # Backward-compat aliases
    def upsert_filter_rule(self, rule):
        from .models import SearchConfig
        if isinstance(rule, SearchConfig):
            return self.upsert_search_config(rule)
        sc = SearchConfig(
            id=rule.id,
            name=rule.id,
            query=rule.query,
            synonyms=rule.synonyms,
            exclude=rule.exclude,
            max_price=rule.max_price,
            min_discount_pct=rule.min_discount_pct,
            schedule=rule.schedule,
            schedule_cron=rule.schedule,
            sites=rule.sites,
            active=rule.active,
            fuzzy=rule.fuzzy,
            attrs=rule.attrs,
        )
        sc.store_ids = None
        return self.upsert_search_config(sc)

    def get_filter_rule(self, rule_id):
        return self.get_search_config(rule_id)

    def get_active_filter_rules(self):
        return self.get_search_configs(active_only=True)

    def delete_filter_rule(self, rule_id):
        return self.delete_search_config(rule_id)


    def match_exists(self, search_config_id: str, product_url: str) -> bool:
        from sqlalchemy import select
        with self.session() as s:
            stmt = select(MatchORM.id).where(
                MatchORM.search_config_id == search_config_id,
                MatchORM.product_url == product_url,
            )
            return s.execute(stmt).scalar_one_or_none() is not None

storage = Storage()