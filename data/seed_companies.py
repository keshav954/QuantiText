"""
Multi-company seeding script — inserts 5 organizations:
  - 2 companies inserted RAW directly into PostgreSQL tables
    (NovaMart Retail Ltd., Orion Industrial Supply)
  - 3 companies ingested via MS Excel (.xlsx) files through upload_service
    (Apex Electronics Co., Urban Threads Apparel, FreshHarvest Grocers)

Usage:
    python -m data.seed_companies
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
SAMPLES_DIR = PROJECT_ROOT / "data" / "samples"

DATABASE_URL_SYNC = os.getenv(
    "DATABASE_URL_SYNC",
    "postgresql+psycopg2://quantitext:changeme_dev_only@localhost:5432/quantitext",
)
DATABASE_URL_ASYNC = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://quantitext:changeme_dev_only@localhost:5432/quantitext",
)

NAMESPACE = uuid.UUID("b9d3e4f5-1122-4455-8899-aabbccddeeff")


def stable_uuid(key: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, key)


def _hash_pwd(plain: str) -> str:
    from app.core.security import hash_password

    return hash_password(plain)


# ── Company Catalog Definitions ───────────────────────────────────────────────

RAW_COMPANIES = [
    {
        "slug": "novamart-retail",
        "name": "NovaMart Retail Ltd.",
        "email": "admin@novamart.local",
        "full_name": "NovaMart Admin",
        "description": "Multi-category home, lifestyle, and kitchen retail chain (raw DB seed)",
        "seed": 101,
        "categories": ["Kitchen & Dining", "Home Decor", "Lighting", "Storage & Org"],
        "regions": [
            ("United Kingdom", "Europe"),
            ("Germany", "Europe"),
            ("France", "Europe"),
        ],
        "products": [
            ("NM-101", "Ceramic Pour-Over Kettle", "Kitchen & Dining", 44.99),
            ("NM-102", "Cast Iron Dutch Oven 5L", "Kitchen & Dining", 89.50),
            ("NM-103", "Bamboo Knife Block Set", "Kitchen & Dining", 54.00),
            ("NM-104", "Nordic Linen Throw Blanket", "Home Decor", 38.00),
            ("NM-105", "Matte Stoneware Vase Trio", "Home Decor", 32.50),
            ("NM-106", "Walnut Wall Mirror 60cm", "Home Decor", 76.00),
            ("NM-107", "Brass Table Desk Lamp", "Lighting", 64.00),
            ("NM-108", "Warm LED Edison Strip 5m", "Lighting", 24.99),
            ("NM-109", "Frosted Glass Pendant Light", "Lighting", 58.00),
            ("NM-110", "Modular Pantry Jar Set (12pc)", "Storage & Org", 29.99),
            ("NM-111", "Woven Seagrass Basket Pair", "Storage & Org", 34.00),
            ("NM-112", "Foldable Underbed Organizer", "Storage & Org", 21.50),
        ],
    },
    {
        "slug": "orion-industrial",
        "name": "Orion Industrial Supply",
        "email": "admin@orion.local",
        "full_name": "Orion Supply Admin",
        "description": "B2B industrial tools, PPE safety gear, and warehouse hardware (raw DB seed)",
        "seed": 202,
        "categories": ["Power Tools", "Safety & PPE", "Fasteners", "Warehouse Gear"],
        "regions": [
            ("United States", "Americas"),
            ("United Kingdom", "Europe"),
            ("India", "Asia-Pacific"),
        ],
        "products": [
            ("OR-201", "Brushless Hammer Drill 18V", "Power Tools", 149.00),
            ("OR-202", "Compact Impact Driver Kit", "Power Tools", 129.00),
            ("OR-203", "Laser Distance Meter 60m", "Power Tools", 68.50),
            ("OR-204", "ANSI Cut-Resistant Gloves (10pk)", "Safety & PPE", 36.00),
            ("OR-205", "Hi-Vis Insulated Work Jacket", "Safety & PPE", 58.00),
            ("OR-206", "Polycarbonate Safety Goggles (12pk)", "Safety & PPE", 28.00),
            ("OR-207", "Stainless Hex Bolt Assortment", "Fasteners", 24.50),
            ("OR-208", "Heavy Duty Anchor Kit M10", "Fasteners", 31.00),
            ("OR-209", "Galvanized Steel Brackets (50pc)", "Fasteners", 42.00),
            ("OR-210", "Hydraulic Pallet Jack Scale", "Warehouse Gear", 210.00),
            ("OR-211", "Industrial Barcode Scanner USB", "Warehouse Gear", 74.00),
            ("OR-212", "Steel Utility Platform Cart", "Warehouse Gear", 118.00),
        ],
    },
]

EXCEL_COMPANIES = [
    {
        "slug": "apex-electronics",
        "name": "Apex Electronics Co.",
        "email": "admin@apex.local",
        "full_name": "Apex Electronics Admin",
        "description": "Consumer electronics & PC peripherals (ingested via MS Excel .xlsx)",
        "filename": "apex_electronics.xlsx",
        "seed": 303,
        "countries": ["United Kingdom", "Germany", "Netherlands", "United States"],
        "products": [
            ("AX-301", "Pro Studio Wireless Headphones", 129.99),
            ("AX-302", "Tactile Mechanical Keyboard RGB", 89.50),
            ("AX-303", "27-inch 4K IPS Creator Monitor", 319.00),
            ("AX-304", "10-in-1 USB-C Thunderbolt Dock", 64.00),
            ("AX-305", "NVMe Portable SSD 1TB", 94.00),
            ("AX-306", "Ergonomic Vertical Mouse", 42.50),
            ("AX-307", "1080p Autofocus Ring Webcam", 54.00),
            ("AX-308", "GaN 100W Fast Wall Charger", 39.99),
            ("AX-309", "Studio Condenser USB Microphone", 78.00),
            ("AX-310", "Aluminum Laptop Riser Stand", 34.00),
        ],
    },
    {
        "slug": "urban-threads",
        "name": "Urban Threads Apparel",
        "email": "admin@urbanthreads.local",
        "full_name": "Urban Threads Admin",
        "description": "Contemporary fashion, outerwear, and footwear brand (ingested via MS Excel .xlsx)",
        "filename": "urban_threads.xlsx",
        "seed": 404,
        "countries": ["United Kingdom", "France", "Spain", "Australia"],
        "products": [
            ("UT-401", "Selvedge Raw Denim Jacket", 98.00),
            ("UT-402", "Merino Wool Crewneck Sweater", 74.00),
            ("UT-403", "Lightweight Trail Running Sneakers", 112.00),
            ("UT-404", "Heavyweight Organic Cotton Hoodie", 62.00),
            ("UT-405", "Tailored Chino Trousers", 56.00),
            ("UT-406", "Waterproof Parka Shell Coat", 135.00),
            ("UT-407", "Waxed Canvas Weekender Tote", 48.00),
            ("UT-408", "Ribbed Cashmere Beanie", 32.00),
            ("UT-409", "Oxford Button-Down Shirt", 49.50),
            ("UT-410", "Leather Chelsea Boots", 145.00),
        ],
    },
    {
        "slug": "freshharvest-grocers",
        "name": "FreshHarvest Grocers",
        "email": "admin@freshharvest.local",
        "full_name": "FreshHarvest Admin",
        "description": "Specialty pantry, coffee, and gourmet foods (ingested via MS Excel .xlsx)",
        "filename": "freshharvest_grocers.xlsx",
        "seed": 505,
        "countries": ["United Kingdom", "Ireland", "Japan", "India"],
        "products": [
            ("FH-501", "Single-Origin Arabica Beans 1kg", 22.50),
            ("FH-502", "Cold-Pressed Extra Virgin Olive Oil", 18.99),
            ("FH-503", "Ceremonial Uji Matcha Tin 100g", 29.00),
            ("FH-504", "Raw Wildflower Blossom Honey 500g", 14.50),
            ("FH-505", "Aged Modena Balsamic Vinegar", 21.00),
            ("FH-506", "Artisan Sourdough Cracker Box (6pk)", 16.00),
            ("FH-507", "Roasted Pistachio Butter Jar", 13.75),
            ("FH-508", "Organic Loose-Leaf Earl Grey", 11.50),
            ("FH-509", "Truffle Infused Sea Salt", 15.25),
            ("FH-510", "Dark Chocolate Sea Salt Bars (12pk)", 26.00),
        ],
    },
]


# ── Raw Direct Database Seeding (2 Companies) ─────────────────────────────────


def seed_raw_company(session: Session, spec: dict) -> uuid.UUID:
    """Insert an entire organization's data directly via raw SQLAlchemy statements."""
    slug = spec["slug"]
    existing = session.execute(
        text("SELECT id FROM orgs WHERE slug = :slug"), {"slug": slug}
    ).scalar_one_or_none()
    if existing:
        log.info(
            "Raw company '%s' already exists (org_id=%s); wiping & reseeding cleanly.",
            spec["name"],
            existing,
        )
        session.execute(text("DELETE FROM orgs WHERE id = :id"), {"id": str(existing)})
        session.commit()

    org_id = stable_uuid(f"org-{slug}")
    user_id = stable_uuid(f"user-{spec['email']}")
    rng = np.random.default_rng(spec["seed"])
    now_dt = datetime.now(UTC)
    today = now_dt.date()

    # 1. Org & Admin User
    session.execute(
        text("""
            INSERT INTO orgs (id, name, slug, description, settings)
            VALUES (:id, :name, :slug, :desc, :settings)
        """),
        {
            "id": str(org_id),
            "name": spec["name"],
            "slug": slug,
            "desc": spec["description"],
            "settings": json.dumps({"source": "raw_db_insert"}),
        },
    )
    session.execute(
        text("""
            INSERT INTO users (id, org_id, email, hashed_password, full_name, role, is_active)
            VALUES (:id, :org_id, :email, :hash, :name, 'admin', true)
        """),
        {
            "id": str(user_id),
            "org_id": str(org_id),
            "email": spec["email"],
            "hash": _hash_pwd("admin123"),
            "name": spec["full_name"],
        },
    )

    # 2. Categories & Products
    cat_ids: dict[str, uuid.UUID] = {}
    for cat_name in spec["categories"]:
        cid = stable_uuid(f"{slug}-cat-{cat_name}")
        cat_ids[cat_name] = cid
        session.execute(
            text(
                "INSERT INTO categories (id, org_id, name, slug) VALUES (:id, :org_id, :name, :slug)"
            ),
            {
                "id": str(cid),
                "org_id": str(org_id),
                "name": cat_name,
                "slug": cat_name.lower().replace(" ", "-").replace("&", "and")[:100],
            },
        )

    prod_ids: dict[str, tuple[uuid.UUID, str, float]] = {}
    for sku, name, cat_name, price in spec["products"]:
        pid = stable_uuid(f"{slug}-prod-{sku}")
        prod_ids[sku] = (pid, name, price)
        session.execute(
            text("""
                INSERT INTO products (id, org_id, category_id, sku, name, unit_price, is_active)
                VALUES (:id, :org_id, :cat_id, :sku, :name, :price, true)
            """),
            {
                "id": str(pid),
                "org_id": str(org_id),
                "cat_id": str(cat_ids[cat_name]),
                "sku": sku,
                "name": name,
                "price": price,
            },
        )

    # 3. Customers (40 per company)
    cust_ids: list[tuple[uuid.UUID, str, str]] = []
    for c_idx in range(40):
        country, region = spec["regions"][c_idx % len(spec["regions"])]
        cid = stable_uuid(f"{slug}-cust-{c_idx}")
        cust_ids.append((cid, country, region))
        session.execute(
            text("""
                INSERT INTO customers (id, org_id, customer_code, country, region)
                VALUES (:id, :org_id, :code, :country, :region)
            """),
            {
                "id": str(cid),
                "org_id": str(org_id),
                "code": f"{slug[:3].upper()}-C{1000 + c_idx}",
                "country": country,
                "region": region,
            },
        )

    # 4. Orders, Order Items, and Daily Sales across last 120 days up to today
    daily_agg: dict[tuple, list[float | int]] = {}
    orders_batch = []
    items_batch = []
    sku_keys = list(prod_ids.keys())

    for day_offset in range(119, -1, -1):
        sale_date = today - timedelta(days=day_offset)
        n_orders_today = int(rng.integers(4, 10))
        for ord_num in range(n_orders_today):
            cust_id, _country, region = cust_ids[int(rng.integers(0, len(cust_ids)))]
            order_id = stable_uuid(f"{slug}-ord-{sale_date}-{ord_num}")
            inv_no = f"{slug[:3].upper()}-{sale_date.strftime('%y%m%d')}-{ord_num:02d}"
            inv_dt = datetime.combine(
                sale_date, datetime.min.time(), tzinfo=UTC
            ) + timedelta(hours=int(rng.integers(8, 20)))

            n_lines = int(rng.integers(1, 4))
            chosen_skus = rng.choice(sku_keys, size=n_lines, replace=False)
            order_total = 0.0

            for sku in chosen_skus:
                pid, _pname, price = prod_ids[str(sku)]
                qty = int(rng.integers(2, 18))
                # Inject realistic spike on first SKU 2 days ago & drop on second SKU yesterday
                if day_offset == 2 and sku == sku_keys[0]:
                    qty = int(rng.integers(65, 95))
                elif day_offset <= 3 and sku == sku_keys[2]:
                    continue

                line_total = round(qty * price, 2)
                order_total += line_total

                items_batch.append(
                    {
                        "id": str(uuid.uuid4()),
                        "order_id": str(order_id),
                        "prod_id": str(pid),
                        "qty": qty,
                        "price": price,
                        "total": line_total,
                    }
                )

                key = (pid, sale_date, region)
                if key not in daily_agg:
                    daily_agg[key] = [0, 0.0]
                daily_agg[key][0] += qty
                daily_agg[key][1] += line_total

            if order_total > 0:
                orders_batch.append(
                    {
                        "id": str(order_id),
                        "org_id": str(org_id),
                        "cust_id": str(cust_id),
                        "inv_no": inv_no,
                        "inv_date": inv_dt,
                        "total": round(order_total, 2),
                    }
                )

    session.execute(
        text("""
            INSERT INTO orders (id, org_id, customer_id, invoice_no, invoice_date, total_amount)
            VALUES (:id, :org_id, :cust_id, :inv_no, :inv_date, :total)
        """),
        orders_batch,
    )
    session.execute(
        text("""
            INSERT INTO order_items (id, order_id, product_id, quantity, unit_price, line_total)
            VALUES (:id, :order_id, :prod_id, :qty, :price, :total)
        """),
        items_batch,
    )

    ds_batch = [
        {
            "id": str(uuid.uuid4()),
            "org_id": str(org_id),
            "prod_id": str(pid),
            "sale_date": sdate,
            "qty": int(vals[0]),
            "rev": round(float(vals[1]), 2),
            "region": reg,
        }
        for (pid, sdate, reg), vals in daily_agg.items()
    ]
    session.execute(
        text("""
            INSERT INTO daily_sales (id, org_id, product_id, sale_date, quantity_sold, revenue, region)
            VALUES (:id, :org_id, :prod_id, :sale_date, :qty, :rev, :region)
        """),
        ds_batch,
    )

    # 5. Synthetic Inventory (make a few critical/low items for demonstration)
    for idx, (sku, (pid, _pname, price)) in enumerate(prod_ids.items()):
        if idx in (1, 3):
            stock, reorder_pt = 6, 45
        elif idx in (4, 7):
            stock, reorder_pt = 28, 40
        else:
            stock, reorder_pt = int(rng.integers(90, 320)), int(rng.integers(30, 60))

        session.execute(
            text("""
                INSERT INTO inventory (
                    id, org_id, product_id, stock_on_hand, reorder_point,
                    lead_time_days, min_order_qty, unit_cost, holding_cost_pct
                )
                VALUES (:id, :org_id, :prod_id, :stock, :reorder, :lead, 10, :cost, 0.20)
            """),
            {
                "id": str(stable_uuid(f"{slug}-inv-{sku}")),
                "org_id": str(org_id),
                "prod_id": str(pid),
                "stock": stock,
                "reorder": reorder_pt,
                "lead": int(rng.choice([5, 7, 10, 14])),
                "cost": round(price * 0.6, 2),
            },
        )

    # 6. Anomalies, Alerts & Closed-Loop Recommendations
    spike_pid = prod_ids[sku_keys[0]][0]
    crit_pid = prod_ids[sku_keys[1]][0]
    anom_id_1 = stable_uuid(f"{slug}-anom-1")
    anom_id_2 = stable_uuid(f"{slug}-anom-2")

    session.execute(
        text("""
            INSERT INTO anomalies (id, org_id, product_id, detected_date, anomaly_type, detector, severity_score, estimated_impact, details, is_dismissed)
            VALUES
              (:a1, :org_id, :p1, :d1, 'revenue_spike', 'zscore', 0.89, 2650.00, :det1, false),
              (:a2, :org_id, :p2, :d2, 'inventory_critical', 'data_quality', 0.84, -1840.00, :det2, false)
        """),
        {
            "a1": str(anom_id_1),
            "a2": str(anom_id_2),
            "org_id": str(org_id),
            "p1": str(spike_pid),
            "p2": str(crit_pid),
            "d1": today - timedelta(days=2),
            "d2": today - timedelta(days=1),
            "det1": json.dumps(
                {"zscore": 3.74, "cause": "Promotional demand surge (raw seed)"}
            ),
            "det2": json.dumps(
                {
                    "stock_on_hand": 6,
                    "reorder_point": 45,
                    "cause": "Stock critically low",
                }
            ),
        },
    )
    session.execute(
        text("""
            INSERT INTO alerts (id, org_id, anomaly_id, title, description, severity, is_read)
            VALUES
              (:al1, :org_id, :a1, :t1, :desc1, 'warning', false),
              (:al2, :org_id, :a2, :t2, :desc2, 'critical', false)
        """),
        {
            "al1": str(stable_uuid(f"{slug}-alert-1")),
            "al2": str(stable_uuid(f"{slug}-alert-2")),
            "org_id": str(org_id),
            "a1": str(anom_id_1),
            "a2": str(anom_id_2),
            "t1": f"Demand Surge Detected on {sku_keys[0]}",
            "t2": f"Critical Stock Alert on {sku_keys[1]} (6 units remaining)",
            "desc1": f"Z-score detector flagged abnormal velocity on {prod_ids[sku_keys[0]][1]}.",
            "desc2": f"Inventory below safety threshold for {prod_ids[sku_keys[1]][1]}.",
        },
    )
    session.execute(
        text("""
            INSERT INTO recommendations (id, org_id, product_id, action_type, reason, parameters, status)
            VALUES (:rid, :org_id, :p2, 'reorder', :reason, :params, 'pending')
        """),
        {
            "rid": str(stable_uuid(f"{slug}-rec-1")),
            "org_id": str(org_id),
            "p2": str(crit_pid),
            "reason": f"Critical stock level (6 units) for {prod_ids[sku_keys[1]][1]}. Expedite replenishment of 120 units.",
            "params": json.dumps(
                {
                    "suggested_qty": 120,
                    "lead_time_days": 7,
                    "urgency": "immediate",
                    "baseline_demand": 14.0,
                }
            ),
        },
    )

    session.commit()
    log.info(
        "RAW company seeded: '%s' | login=%s / admin123 | orders=%d | daily_sales=%d",
        spec["name"],
        spec["email"],
        len(orders_batch),
        len(ds_batch),
    )
    return org_id


# ── MS Excel (.xlsx) Generation & Ingestion (3 Companies) ─────────────────────


def generate_excel_workbook(spec: dict) -> Path:
    """Create a realistic MS Excel (.xlsx) transactional file for a company."""
    SAMPLES_DIR.mkdir(parents=True, exist_ok=True)
    xlsx_path = SAMPLES_DIR / spec["filename"]

    rng = np.random.default_rng(spec["seed"])
    today = datetime.now(UTC).date()
    rows = []
    inv_counter = spec["seed"] * 1000

    for day_offset in range(89, -1, -1):
        sale_date = today - timedelta(days=day_offset)
        n_orders = int(rng.integers(3, 7))
        for _ in range(n_orders):
            inv_counter += 1
            cust_id = f"CUST-{spec['seed']}-{int(rng.integers(100, 135))}"
            country = str(rng.choice(spec["countries"]))
            n_lines = int(rng.integers(1, 4))
            chosen = rng.choice(len(spec["products"]), size=n_lines, replace=False)
            for idx in chosen:
                sku, desc, price = spec["products"][int(idx)]
                qty = int(rng.integers(1, 15))
                if day_offset == 1 and int(idx) == 0:
                    qty = int(
                        rng.integers(45, 70)
                    )  # realistic spike for anomaly detection
                rows.append(
                    {
                        "InvoiceNo": f"XL-{inv_counter}",
                        "InvoiceDate": sale_date.strftime("%Y-%m-%d"),
                        "StockCode": sku,
                        "Description": desc,
                        "Quantity": qty,
                        "UnitPrice": price,
                        "CustomerID": cust_id,
                        "Country": country,
                    }
                )

    df = pd.DataFrame(rows)
    with pd.ExcelWriter(xlsx_path, engine="openpyxl") as writer:
        df.to_excel(writer, sheet_name="SalesTransactions", index=False)

    log.info("Generated MS Excel file: %s (%d rows)", xlsx_path, len(df))
    return xlsx_path


async def ingest_excel_company(
    session_factory: async_sessionmaker[AsyncSession], spec: dict
) -> None:
    """Create org + admin user, then ingest its MS Excel .xlsx file via upload_service."""
    from app.services import anomaly_service, upload_service

    xlsx_path = generate_excel_workbook(spec)
    content = xlsx_path.read_bytes()
    slug = spec["slug"]

    async with session_factory() as db:
        existing = (
            await db.execute(
                text("SELECT id FROM orgs WHERE slug = :slug"), {"slug": slug}
            )
        ).scalar_one_or_none()
        if existing:
            await db.execute(
                text("DELETE FROM orgs WHERE id = :id"), {"id": str(existing)}
            )
            await db.commit()

        org_id = stable_uuid(f"org-{slug}")
        user_id = stable_uuid(f"user-{spec['email']}")

        await db.execute(
            text("""
                INSERT INTO orgs (id, name, slug, description, settings)
                VALUES (:id, :name, :slug, :desc, :settings)
            """),
            {
                "id": str(org_id),
                "name": spec["name"],
                "slug": slug,
                "desc": spec["description"],
                "settings": json.dumps(
                    {"source": "ms_excel_xlsx", "excel_file": spec["filename"]}
                ),
            },
        )
        await db.execute(
            text("""
                INSERT INTO users (id, org_id, email, hashed_password, full_name, role, is_active)
                VALUES (:id, :org_id, :email, :hash, :name, 'admin', true)
            """),
            {
                "id": str(user_id),
                "org_id": str(org_id),
                "email": spec["email"],
                "hash": _hash_pwd("admin123"),
                "name": spec["full_name"],
            },
        )
        await db.commit()

        # Run full BYOD MS Excel onboarding pipeline
        stored_name = await upload_service.save_upload(spec["filename"], content)
        preview = await upload_service.preview_upload(stored_name)
        mappings = preview["suggested_mappings"]
        validation = await upload_service.validate_upload(stored_name, mappings)
        if not validation["is_valid"]:
            raise RuntimeError(
                f"Validation failed for {spec['filename']}: {validation['errors']}"
            )

        load_res = await upload_service.load_upload(
            db,
            org_id=org_id,
            filename=stored_name,
            mappings=mappings,
            replace_existing=True,
        )
        if not load_res["success"]:
            raise RuntimeError(
                f"Excel load failed for {spec['filename']}: {load_res['message']}"
            )

        # Run anomaly + closed-loop detection on the ingested Excel sales
        anom_res = await anomaly_service.run_detection(
            db, org_id=org_id, lookback_days=30
        )

        log.info(
            "MS EXCEL company ingested: '%s' | file=%s | login=%s / admin123 | rows=%d | products=%d | orders=%d | anomalies=%d",
            spec["name"],
            spec["filename"],
            spec["email"],
            load_res["rows_loaded"],
            load_res["products_created"],
            load_res["orders_created"],
            anom_res.get("new_anomalies", 0),
        )


async def main_async() -> None:
    # 1. Seed 2 RAW companies via synchronous SQLAlchemy engine
    sync_engine = create_engine(DATABASE_URL_SYNC)
    with Session(sync_engine) as session:
        for spec in RAW_COMPANIES:
            seed_raw_company(session, spec)
    sync_engine.dispose()

    # 2. Generate & ingest 3 MS Excel (.xlsx) companies via async upload_service
    async_engine = create_async_engine(DATABASE_URL_ASYNC)
    session_factory = async_sessionmaker(async_engine, expire_on_commit=False)
    try:
        for spec in EXCEL_COMPANIES:
            await ingest_excel_company(session_factory, spec)
    finally:
        await async_engine.dispose()


if __name__ == "__main__":
    asyncio.run(main_async())
