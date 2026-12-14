"""
Download and ingest a real public Kaggle retail dataset, then train LightGBM
forecasting models across all SKUs and evaluate 3-fold walk-forward CV metrics.

Dataset:
    anirudhchauhan/retail-store-inventory-forecasting-dataset
    (73,100 rows, 20 products, 731 daily dates, Units Sold, Price, Category, Region, Inventory Level)

Usage:
    python -m data.seed_kaggle

Data honesty note:
    Sales quantities, unit prices, categories, regions, and closing inventory
    stock levels come from the Kaggle dataset (dates shifted forward uniformly so
    the latest date aligns with today for live dashboard exploration while
    preserving exact daily values). Lead-time and holding-cost parameters remain
    SYNTHETIC per AGENTS.md.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import shutil
import sys
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import Session

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
log = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
if BACKEND_DIR.exists() and str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
KAGGLE_DIR = PROJECT_ROOT / "data" / "kaggle"
KAGGLE_DATASET = "anirudhchauhan/retail-store-inventory-forecasting-dataset"
CSV_NAME = "retail_store_inventory.csv"

DATABASE_URL_SYNC = os.getenv(
    "DATABASE_URL_SYNC",
    "postgresql+psycopg2://quantitext:changeme_dev_only@localhost:5432/quantitext",
)
DATABASE_URL_ASYNC = os.getenv(
    "DATABASE_URL",
    "postgresql+asyncpg://quantitext:changeme_dev_only@localhost:5432/quantitext",
)

NAMESPACE = uuid.UUID("c7e8f9a0-3344-5566-7788-99aabbccdde0")


def stable_uuid(key: str) -> uuid.UUID:
    return uuid.uuid5(NAMESPACE, key)


def download_kaggle_csv() -> Path:
    """Download Kaggle dataset via kagglehub (or reuse cached CSV in data/kaggle/)."""
    KAGGLE_DIR.mkdir(parents=True, exist_ok=True)
    cached_csv = KAGGLE_DIR / CSV_NAME
    if cached_csv.exists() and cached_csv.stat().st_size > 0:
        log.info("Using cached Kaggle CSV: %s", cached_csv)
        return cached_csv

    import kagglehub

    log.info("Downloading Kaggle dataset '%s'...", KAGGLE_DATASET)
    dl_dir = Path(kagglehub.dataset_download(KAGGLE_DATASET))
    src_csv = dl_dir / CSV_NAME
    if not src_csv.exists():
        matches = list(dl_dir.glob("*.csv"))
        if not matches:
            raise FileNotFoundError(
                f"No CSV file found in downloaded Kaggle folder: {dl_dir}"
            )
        src_csv = matches[0]
    shutil.copy2(src_csv, cached_csv)
    log.info(
        "Copied Kaggle dataset to %s (%d bytes)", cached_csv, cached_csv.stat().st_size
    )
    return cached_csv


def seed_kaggle_org(csv_path: Path) -> tuple[uuid.UUID, int]:
    """Load Kaggle CSV into PostgreSQL under 'Kaggle Retail Analytics' org."""
    from app.core.security import hash_password

    df = pd.read_csv(csv_path)
    df["Date"] = pd.to_datetime(df["Date"]).dt.date
    orig_min, orig_max = df["Date"].min(), df["Date"].max()
    today = date.today()
    shift_days = (today - orig_max).days
    df["ShiftedDate"] = df["Date"].apply(lambda d: d + timedelta(days=shift_days))
    df["Revenue"] = (df["Units Sold"].astype(float) * df["Price"].astype(float)).round(
        2
    )

    slug = "kaggle-retail"
    org_id = stable_uuid(f"org-{slug}")
    user_id = stable_uuid("user-admin@kaggle.local")

    engine = create_engine(DATABASE_URL_SYNC)
    with Session(engine) as session:
        existing = session.execute(
            text("SELECT id FROM orgs WHERE slug = :slug"), {"slug": slug}
        ).scalar_one_or_none()
        if existing:
            log.info(
                "Removing previous '%s' org (%s) before fresh Kaggle load...",
                slug,
                existing,
            )
            session.execute(
                text("DELETE FROM orgs WHERE id = :id"), {"id": str(existing)}
            )
            session.commit()

        session.execute(
            text("""
                INSERT INTO orgs (id, name, slug, description, settings)
                VALUES (:id, :name, :slug, :desc, :settings)
            """),
            {
                "id": str(org_id),
                "name": "Kaggle Retail Analytics",
                "slug": slug,
                "desc": (
                    f"Real Kaggle dataset ({KAGGLE_DATASET}): 73,100 store-product daily rows, "
                    f"originally {orig_min}..{orig_max}, shifted +{shift_days}d to {today}."
                ),
                "settings": json.dumps(
                    {
                        "source": "kaggle_dataset",
                        "dataset": KAGGLE_DATASET,
                        "original_range": f"{orig_min}..{orig_max}",
                        "shift_days": shift_days,
                    }
                ),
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
                "email": "admin@kaggle.local",
                "hash": hash_password("admin123"),
                "name": "Kaggle Retail Admin",
            },
        )

        # Categories
        cat_ids: dict[str, uuid.UUID] = {}
        for cat_name in sorted(df["Category"].dropna().unique()):
            cid = stable_uuid(f"{slug}-cat-{cat_name}")
            cat_ids[str(cat_name)] = cid
            session.execute(
                text(
                    "INSERT INTO categories (id, org_id, name, slug) VALUES (:id, :org_id, :name, :slug)"
                ),
                {
                    "id": str(cid),
                    "org_id": str(org_id),
                    "name": str(cat_name),
                    "slug": str(cat_name).lower().replace(" ", "-"),
                },
            )

        # Products (20 real SKUs from Kaggle: P0001..P0020)
        prod_summary = (
            df.groupby("Product ID")
            .agg(category=("Category", "first"), price=("Price", "mean"))
            .reset_index()
        )
        prod_map: dict[str, uuid.UUID] = {}
        for _, row in prod_summary.iterrows():
            sku = str(row["Product ID"])
            cat = str(row["category"])
            price = round(float(row["price"]), 2)
            pid = stable_uuid(f"{slug}-prod-{sku}")
            prod_map[sku] = pid
            session.execute(
                text("""
                    INSERT INTO products (id, org_id, category_id, sku, name, unit_price, is_active)
                    VALUES (:id, :org_id, :cat_id, :sku, :name, :price, true)
                """),
                {
                    "id": str(pid),
                    "org_id": str(org_id),
                    "cat_id": str(cat_ids[cat]),
                    "sku": sku,
                    "name": f"{cat} {sku}",
                    "price": price,
                },
            )

        # Store-Region proxy customers (no PII)
        store_regions = (
            df[["Store ID", "Region"]].drop_duplicates().reset_index(drop=True)
        )
        cust_map: dict[tuple[str, str], uuid.UUID] = {}
        for _, row in store_regions.iterrows():
            st, reg = str(row["Store ID"]), str(row["Region"])
            cid = stable_uuid(f"{slug}-store-{st}-{reg}")
            cust_map[(st, reg)] = cid
            session.execute(
                text("""
                    INSERT INTO customers (id, org_id, customer_code, country, region)
                    VALUES (:id, :org_id, :code, :country, :region)
                """),
                {
                    "id": str(cid),
                    "org_id": str(org_id),
                    "code": f"{st}-{reg[:2].upper()}",
                    "country": "United States",
                    "region": reg,
                },
            )

        # Daily sales aggregated per (Product ID, ShiftedDate, Region)
        ds_grouped = (
            df.groupby(["Product ID", "ShiftedDate", "Region"])
            .agg(qty=("Units Sold", "sum"), rev=("Revenue", "sum"))
            .reset_index()
        )
        ds_batch = [
            {
                "id": str(uuid.uuid4()),
                "org_id": str(org_id),
                "prod_id": str(prod_map[str(r["Product ID"])]),
                "sale_date": r["ShiftedDate"],
                "qty": int(r["qty"]),
                "rev": round(float(r["rev"]), 2),
                "region": str(r["Region"]),
            }
            for _, r in ds_grouped.iterrows()
        ]
        for start in range(0, len(ds_batch), 5000):
            session.execute(
                text("""
                    INSERT INTO daily_sales (id, org_id, product_id, sale_date, quantity_sold, revenue, region)
                    VALUES (:id, :org_id, :prod_id, :sale_date, :qty, :rev, :region)
                """),
                ds_batch[start : start + 5000],
            )

        # Orders grouped per (Store ID, ShiftedDate, Region) + order_items
        ord_grouped = df.groupby(["Store ID", "ShiftedDate", "Region"])
        orders_batch = []
        items_batch = []
        for idx, ((st, sdate, reg), grp) in enumerate(ord_grouped):
            oid = stable_uuid(f"{slug}-ord-{st}-{sdate}-{reg}")
            orders_batch.append(
                {
                    "id": str(oid),
                    "org_id": str(org_id),
                    "cust_id": str(cust_map[(str(st), str(reg))]),
                    "inv_no": f"KAG-{sdate.strftime('%y%m%d')}-{idx:04d}",
                    "inv_date": datetime.combine(sdate, datetime.min.time(), tzinfo=UTC)
                    + timedelta(hours=12),
                    "total": round(float(grp["Revenue"].sum()), 2),
                }
            )
            for _, item in grp.iterrows():
                qty = int(item["Units Sold"])
                if qty <= 0:
                    continue
                items_batch.append(
                    {
                        "id": str(uuid.uuid4()),
                        "order_id": str(oid),
                        "prod_id": str(prod_map[str(item["Product ID"])]),
                        "qty": qty,
                        "price": round(float(item["Price"]), 2),
                        "total": round(float(item["Revenue"]), 2),
                    }
                )

        for start in range(0, len(orders_batch), 2500):
            session.execute(
                text("""
                    INSERT INTO orders (id, org_id, customer_id, invoice_no, invoice_date, total_amount)
                    VALUES (:id, :org_id, :cust_id, :inv_no, :inv_date, :total)
                """),
                orders_batch[start : start + 2500],
            )
        for start in range(0, len(items_batch), 5000):
            session.execute(
                text("""
                    INSERT INTO order_items (id, order_id, product_id, quantity, unit_price, line_total)
                    VALUES (:id, :order_id, :prod_id, :qty, :price, :total)
                """),
                items_batch[start : start + 5000],
            )

        # Inventory using real latest Kaggle Inventory Level (mean across stores on max date)
        latest_df = df[df["ShiftedDate"] == today]
        latest_inv = (
            latest_df.groupby("Product ID")
            .agg(stock=("Inventory Level", "sum"), price=("Price", "mean"))
            .reset_index()
        )
        avg_daily_by_sku = df.groupby("Product ID")["Units Sold"].mean().to_dict()
        for _, row in latest_inv.iterrows():
            sku = str(row["Product ID"])
            stock = int(row["stock"])
            price = float(row["price"])
            avg_daily = float(avg_daily_by_sku.get(sku, 50.0))
            reorder_pt = max(20, round(avg_daily * 7))
            session.execute(
                text("""
                    INSERT INTO inventory (
                        id, org_id, product_id, stock_on_hand, reorder_point,
                        lead_time_days, min_order_qty, unit_cost, holding_cost_pct
                    )
                    VALUES (:id, :org_id, :prod_id, :stock, :reorder, 7, 25, :cost, 0.20)
                """),
                {
                    "id": str(stable_uuid(f"{slug}-inv-{sku}")),
                    "org_id": str(org_id),
                    "prod_id": str(prod_map[sku]),
                    "stock": stock,
                    "reorder": reorder_pt,
                    "cost": round(price * 0.65, 2),
                },
            )

        session.commit()
        log.info(
            "Seeded Kaggle org '%s' (login=admin@kaggle.local / admin123): %d daily_sales rows, %d orders, %d items, 20 SKUs",
            slug,
            len(ds_batch),
            len(orders_batch),
            len(items_batch),
        )
        return org_id, len(df)


async def train_kaggle_models_and_detect(org_id: uuid.UUID) -> list[dict]:
    """Run anomaly detection + train LightGBMForecaster with 3-fold CV across all 20 Kaggle SKUs."""
    from app.core.redis import redis_pool
    from app.services import anomaly_service
    from app.services.forecasting_service import get_forecast

    engine = create_async_engine(DATABASE_URL_ASYNC)
    session_factory: async_sessionmaker[AsyncSession] = async_sessionmaker(
        engine, expire_on_commit=False
    )

    results: list[dict] = []
    try:
        async with session_factory() as db:
            anom_res = await anomaly_service.run_detection(
                db, org_id=org_id, lookback_days=30
            )
            log.info("Kaggle anomaly detection: %s", anom_res)

            prods = (
                await db.execute(
                    text(
                        "SELECT id, sku, name FROM products WHERE org_id = :org_id ORDER BY sku"
                    ),
                    {"org_id": str(org_id)},
                )
            ).fetchall()

            for pid, sku, pname in prods:
                t0 = time.monotonic()
                res = await get_forecast(
                    db,
                    redis_pool,
                    org_id=org_id,
                    product_id=uuid.UUID(str(pid)),
                    horizon=30,
                    force_retrain=True,
                )
                dt = time.monotonic() - t0
                results.append(
                    {
                        "sku": sku,
                        "name": pname,
                        "model": res.get("model_name"),
                        "mape": res.get("mape"),
                        "train_seconds": round(dt, 2),
                        "top_shap": list((res.get("shap_features") or {}).keys())[:3],
                    }
                )
                log.info(
                    "[%.2fs] Trained Kaggle %s (%s) -> mape=%s",
                    dt,
                    sku,
                    pname,
                    res.get("mape"),
                )
    finally:
        await engine.dispose()

    return results


def write_eval_markdown(results: list[dict], raw_rows: int) -> None:
    """Save actual script-observed Kaggle training results to docs/eval/kaggle_forecast_results.md."""
    out_path = PROJECT_ROOT / "docs" / "eval" / "kaggle_forecast_results.md"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    mapes = [r["mape"] for r in results if r["mape"] is not None]
    times = [r["train_seconds"] for r in results]
    mean_mape = round(float(np.mean(mapes)), 2) if mapes else float("nan")
    median_mape = round(float(np.median(mapes)), 2) if mapes else float("nan")
    total_time = round(sum(times), 2)

    lines = [
        "# Kaggle Dataset LightGBM Training Results",
        "",
        f"> Dataset: `{KAGGLE_DATASET}` (`{raw_rows:,}` rows, 20 SKUs, 731 daily dates)",
        "> Horizon: **30 days** | Validation: **3-fold walk-forward CV**",
        "> Generated by: `python -m data.seed_kaggle`",
        "",
        "## Aggregate Metrics",
        "",
        f"- **SKUs Trained:** `{len(results)}`",
        f"- **Total Training + CV + Forecast Time:** `{total_time:.2f}s` (avg `{total_time / max(len(results), 1):.2f}s` / SKU)",
        f"- **Mean 30-Day CV MAPE:** `{mean_mape}%`",
        f"- **Median 30-Day CV MAPE:** `{median_mape}%`",
        "",
        "## Per-SKU Results",
        "",
        "| SKU | Product | 30d CV MAPE (%) | Time (s) | Top SHAP Features |",
        "|---|---|---:|---:|---|",
    ]
    for r in results:
        mape_str = f"{r['mape']:.2f}" if r["mape"] is not None else "N/A"
        shap_str = ", ".join(r["top_shap"]) or "—"
        lines.append(
            f"| {r['sku']} | {r['name']} | {mape_str} | {r['train_seconds']:.2f} | {shap_str} |"
        )
    lines.append("")
    out_path.write_text("\n".join(lines), encoding="utf-8")
    log.info("Wrote Kaggle evaluation report: %s", out_path)


def main() -> None:
    csv_path = download_kaggle_csv()
    org_id, raw_rows = seed_kaggle_org(csv_path)
    t0 = time.monotonic()
    results = asyncio.run(train_kaggle_models_and_detect(org_id))
    log.info("Completed all 20 Kaggle LightGBM models in %.2fs", time.monotonic() - t0)
    write_eval_markdown(results, raw_rows)


if __name__ == "__main__":
    main()
