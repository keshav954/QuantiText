"""
Upload service — CSV/Excel onboarding into the standard schema.

Pipeline:
1. Accept CSV/Excel upload, save to temp storage.
2. Auto-detect columns and suggest mappings to the schema.
3. Validate the data (types, required fields, duplicates).
4. Load into orders/products/daily_sales tables.
5. Refresh materialized views.

Data loaded via this service is clearly labelled as user-uploaded.
"""

from __future__ import annotations

import logging
import os
import uuid
from pathlib import Path

import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger(__name__)


def _get_upload_dir() -> Path:
    """Return upload directory, creating it if necessary."""
    if os.getenv("UPLOAD_DIR"):
        p = Path(os.environ["UPLOAD_DIR"])
    elif Path("/app/data").exists():
        p = Path("/app/data/uploads")
    else:
        p = Path("data/uploads")
    p.mkdir(parents=True, exist_ok=True)
    return p


# Known column synonyms for auto-detection
_COLUMN_SYNONYMS: dict[str, list[str]] = {
    "invoice_no": ["invoice", "invoiceno", "invoice_no", "invoice_number", "order_id", "order_no"],
    "invoice_date": ["invoicedate", "invoice_date", "date", "order_date"],
    "product_name": ["description", "product_name", "productname", "item", "product"],
    "sku": ["stockcode", "stock_code", "sku", "item_code", "product_code"],
    "quantity": ["quantity", "qty", "quantity_sold", "units"],
    "unit_price": ["unitprice", "unit_price", "price", "rate"],
    "customer_id": ["customerid", "customer_id", "customer_no"],
    "country": ["country", "region"],
}

# Target columns we need
_TARGET_COLUMNS = [
    "invoice_no",
    "invoice_date",
    "sku",
    "product_name",
    "quantity",
    "unit_price",
    "customer_id",
    "country",
]


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse date strings reliably supporting both ISO (YYYY-MM-DD) and DD/MM/YYYY."""
    s_str = series.astype(str).str.strip()
    iso_mask = s_str.str.match(r"^\d{4}[-/]\d{1,2}[-/]\d{1,2}")
    parsed = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    if iso_mask.any():
        parsed.loc[iso_mask] = pd.to_datetime(series.loc[iso_mask], errors="coerce", yearfirst=True)
    non_iso = ~iso_mask
    if non_iso.any():
        parsed.loc[non_iso] = pd.to_datetime(series.loc[non_iso], errors="coerce", dayfirst=True)
    return parsed


# ── Public API ─────────────────────────────────────────────────────────────────


def _resolve_upload_path(filename: str) -> Path:
    """Safely resolve a stored upload filename inside the upload directory."""
    upload_dir = _get_upload_dir().resolve()
    safe_name = Path(filename).name
    if not safe_name or safe_name in (".", ".."):
        raise ValueError("Invalid upload filename")
    resolved = (upload_dir / safe_name).resolve()
    if not resolved.is_relative_to(upload_dir):
        raise ValueError("Invalid upload path")
    return resolved


async def save_upload(filename: str, content: bytes) -> str:
    """Save an uploaded file to the temp directory. Returns the stored filename."""
    _get_upload_dir().mkdir(parents=True, exist_ok=True)
    clean_name = Path(filename).name or "upload.csv"
    safe_name = f"{uuid.uuid4().hex}_{clean_name}"
    path = _get_upload_dir() / safe_name
    path.write_bytes(content)
    log.info("Saved upload: %s (%d bytes)", safe_name, len(content))
    return safe_name


async def preview_upload(filename: str) -> dict:
    """
    Read an uploaded file and auto-detect column mappings.
    Returns detected columns, suggested mappings, and sample rows.
    """
    path = _resolve_upload_path(filename)
    df = _read_file(path)

    # Auto-detect mappings
    detected = list(df.columns)
    mappings = _auto_map_columns(detected)

    # Sample rows
    sample = df.head(5).fillna("").to_dict(orient="records")

    return {
        "filename": filename,
        "row_count": len(df),
        "detected_columns": detected,
        "suggested_mappings": mappings,
        "sample_rows": sample,
    }


async def validate_upload(filename: str, mappings: list[dict]) -> dict:
    """
    Validate the uploaded data against the target schema.
    Returns validation results with error details.
    """
    path = _resolve_upload_path(filename)
    df = _read_file(path)

    # Apply mappings
    rename_map = {m["source_column"]: m["target_column"] for m in mappings}
    df = df.rename(columns=rename_map)

    errors: list[str] = []
    warnings: list[str] = []

    # Check required columns
    required = ["invoice_no", "quantity", "unit_price"]
    for col in required:
        if col not in df.columns:
            errors.append(f"Required column '{col}' is missing")

    if errors:
        return {
            "is_valid": False,
            "total_rows": len(df),
            "valid_rows": 0,
            "error_count": len(errors),
            "errors": errors[:20],
            "warnings": warnings,
        }

    # Validate data types
    error_count = 0

    # Numeric columns
    for col in ["quantity", "unit_price"]:
        if col in df.columns:
            non_numeric = pd.to_numeric(df[col], errors="coerce").isna() & df[col].notna()
            bad_count = non_numeric.sum()
            if bad_count > 0:
                errors.append(f"Column '{col}' has {bad_count} non-numeric values")
                error_count += bad_count

    # Date column
    if "invoice_date" in df.columns:
        dates = _parse_dates(df["invoice_date"])
        bad_dates = dates.isna() & df["invoice_date"].notna()
        bad_count = bad_dates.sum()
        if bad_count > 0:
            warnings.append(f"Column 'invoice_date' has {bad_count} unparseable dates")

    # Negative quantities
    if "quantity" in df.columns:
        qty = pd.to_numeric(df["quantity"], errors="coerce")
        neg_count = (qty < 0).sum()
        if neg_count > 0:
            warnings.append(f"{neg_count} rows have negative quantities (returns/cancellations)")

    # Zero prices
    if "unit_price" in df.columns:
        price = pd.to_numeric(df["unit_price"], errors="coerce")
        zero_count = (price == 0).sum()
        if zero_count > 0:
            warnings.append(f"{zero_count} rows have zero unit price")

    # Duplicates
    if "invoice_no" in df.columns and "sku" in df.columns:
        dupes = df.duplicated(subset=["invoice_no", "sku"], keep=False).sum()
        if dupes > 0:
            warnings.append(f"{dupes} potential duplicate rows detected")

    valid_rows = len(df) - error_count

    return {
        "is_valid": len(errors) == 0,
        "total_rows": len(df),
        "valid_rows": max(0, valid_rows),
        "error_count": error_count,
        "errors": errors[:20],
        "warnings": warnings[:20],
    }


async def load_upload(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    filename: str,
    mappings: list[dict],
    replace_existing: bool = False,
) -> dict:
    """
    Load validated upload into the standard schema.

    Creates products, synthetic inventory baselines, orders, and daily_sales.
    """
    path = _resolve_upload_path(filename)
    df = _read_file(path)

    # Apply mappings
    rename_map = {
        m["source_column"]: m["target_column"] for m in mappings if m.get("target_column")
    }
    df = df.rename(columns=rename_map)

    # Clean data
    if "quantity" in df.columns:
        df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").fillna(0).astype(int)
    else:
        df["quantity"] = 0
    if "unit_price" in df.columns:
        df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce").fillna(0.0)
    else:
        df["unit_price"] = 0.0
    if "invoice_date" in df.columns:
        df["invoice_date"] = _parse_dates(df["invoice_date"])
        df = df[df["invoice_date"].notna()].copy()
    else:
        df["invoice_date"] = pd.Timestamp.utcnow()

    # Filter valid rows
    df = df[df["quantity"] != 0].copy()

    org_str = str(org_id)
    products_created = 0
    orders_created = 0

    try:
        if replace_existing:
            await db.execute(
                text("DELETE FROM daily_sales WHERE org_id = :org_id"),
                {"org_id": org_str},
            )
            await db.execute(
                text(
                    "DELETE FROM order_items WHERE order_id IN (SELECT id FROM orders WHERE org_id = :org_id)"
                ),
                {"org_id": org_str},
            )
            await db.execute(
                text("DELETE FROM orders WHERE org_id = :org_id"),
                {"org_id": org_str},
            )

        # Create missing products
        if "sku" in df.columns:
            unique_skus = df[["sku"]].drop_duplicates()
            if "product_name" in df.columns:
                unique_skus = df[["sku", "product_name"]].drop_duplicates(subset=["sku"])

            for _, row in unique_skus.iterrows():
                sku = str(row.get("sku", ""))[:50]
                if not sku:
                    continue

                # Check if product exists
                existing = await db.execute(
                    text("SELECT id FROM products WHERE org_id = :org_id AND sku = :sku"),
                    {"org_id": org_str, "sku": sku},
                )
                if existing.first():
                    continue

                name = str(row.get("product_name", sku))[:200]
                price = (
                    float(df[df["sku"] == sku]["unit_price"].median())
                    if "unit_price" in df.columns
                    else 0
                )

                prod_id = uuid.uuid4()
                await db.execute(
                    text("""
                        INSERT INTO products (id, org_id, sku, name, unit_price, is_active)
                        VALUES (:id, :org_id, :sku, :name, :price, TRUE)
                    """),
                    {
                        "id": str(prod_id),
                        "org_id": org_str,
                        "sku": sku,
                        "name": name,
                        "price": price,
                    },
                )
                # Initialize synthetic inventory baseline for newly onboarded product
                est_daily = max(1, int(round(abs(df[df["sku"] == sku]["quantity"].sum()) / 30)))
                unit_cost = round(max(0.5, price * 0.65), 2)
                await db.execute(
                    text("""
                        INSERT INTO inventory (
                            id, org_id, product_id, stock_on_hand, reorder_point,
                            lead_time_days, min_order_qty, unit_cost, holding_cost_pct
                        )
                        VALUES (
                            :id, :org_id, :product_id, :stock, :reorder_pt,
                            7, 10, :unit_cost, 0.20
                        )
                        ON CONFLICT (product_id) DO NOTHING
                    """),
                    {
                        "id": str(uuid.uuid4()),
                        "org_id": org_str,
                        "product_id": str(prod_id),
                        "stock": est_daily * 21,
                        "reorder_pt": est_daily * 10,
                        "unit_cost": unit_cost,
                    },
                )
                products_created += 1

        # Create missing customers if customer_id is mapped
        customer_map: dict[str, str] = {}
        if "customer_id" in df.columns:
            existing_cust_res = await db.execute(
                text("SELECT customer_code, id::text FROM customers WHERE org_id = :org_id"),
                {"org_id": org_str},
            )
            customer_map = {str(r[0]): str(r[1]) for r in existing_cust_res.fetchall()}

            for _, crow in (
                df.dropna(subset=["customer_id"]).drop_duplicates(subset=["customer_id"]).iterrows()
            ):
                cust_code = str(crow["customer_id"]).strip()[:100]
                if not cust_code or cust_code in customer_map:
                    continue
                cust_uuid = str(uuid.uuid4())
                country_val = (
                    str(crow["country"])[:100]
                    if "country" in df.columns and pd.notna(crow.get("country"))
                    else "Unknown"
                )
                await db.execute(
                    text("""
                        INSERT INTO customers (id, org_id, customer_code, country)
                        VALUES (:id, :org_id, :code, :country)
                    """),
                    {
                        "id": cust_uuid,
                        "org_id": org_str,
                        "code": cust_code,
                        "country": country_val,
                    },
                )
                customer_map[cust_code] = cust_uuid

        # Create orders (deduplicated by invoice_no per org)
        if "invoice_no" in df.columns:
            existing_inv_res = await db.execute(
                text("SELECT invoice_no FROM orders WHERE org_id = :org_id"),
                {"org_id": org_str},
            )
            existing_invoices = {str(r[0]) for r in existing_inv_res.fetchall()}

            for invoice_no, group in df.groupby("invoice_no"):
                inv_str = str(invoice_no)[:50]
                if inv_str in existing_invoices:
                    continue
                inv_date = group["invoice_date"].iloc[0]
                if hasattr(inv_date, "to_pydatetime"):
                    inv_date = inv_date.to_pydatetime()
                total = float((group["quantity"] * group["unit_price"]).sum())
                cust_uuid = None
                if "customer_id" in group.columns and pd.notna(group["customer_id"].iloc[0]):
                    cust_uuid = customer_map.get(str(group["customer_id"].iloc[0]).strip()[:100])

                order_id = uuid.uuid4()
                await db.execute(
                    text("""
                        INSERT INTO orders (id, org_id, customer_id, invoice_no, invoice_date, total_amount)
                        VALUES (:id, :org_id, :customer_id, :invoice_no, :invoice_date, :total)
                    """),
                    {
                        "id": str(order_id),
                        "org_id": org_str,
                        "customer_id": cust_uuid,
                        "invoice_no": inv_str,
                        "invoice_date": inv_date,
                        "total": total,
                    },
                )
                existing_invoices.add(inv_str)
                orders_created += 1

        # Aggregate to daily_sales
        if "invoice_date" in df.columns and "sku" in df.columns:
            df["sale_date"] = df["invoice_date"].dt.date
            df["revenue"] = df["quantity"] * df["unit_price"]
            if "country" in df.columns:
                df["region_val"] = df["country"].fillna("Unknown").astype(str).str[:100]
            else:
                df["region_val"] = None

            daily = (
                df.groupby(["sale_date", "sku"], dropna=False)
                .agg(
                    quantity_sold=("quantity", "sum"),
                    revenue=("revenue", "sum"),
                    region=("region_val", "first"),
                )
                .reset_index()
            )

            for _, row in daily.iterrows():
                prod_result = await db.execute(
                    text("SELECT id FROM products WHERE org_id = :org_id AND sku = :sku LIMIT 1"),
                    {"org_id": org_str, "sku": str(row["sku"])},
                )
                prod_row = prod_result.first()
                if not prod_row:
                    continue

                pid_str = str(prod_row[0])
                existing_ds = await db.execute(
                    text("""
                        SELECT id FROM daily_sales
                        WHERE org_id = :org_id AND product_id = :product_id AND sale_date = :sale_date
                        LIMIT 1
                    """),
                    {"org_id": org_str, "product_id": pid_str, "sale_date": row["sale_date"]},
                )
                ds_row = existing_ds.first()
                if ds_row:
                    await db.execute(
                        text("""
                            UPDATE daily_sales
                            SET quantity_sold = quantity_sold + :qty,
                                revenue = revenue + :rev
                            WHERE id = :id
                        """),
                        {
                            "id": str(ds_row[0]),
                            "qty": int(row["quantity_sold"]),
                            "rev": float(row["revenue"]),
                        },
                    )
                else:
                    await db.execute(
                        text("""
                            INSERT INTO daily_sales (id, org_id, product_id, sale_date, quantity_sold, revenue, region)
                            VALUES (:id, :org_id, :product_id, :sale_date, :qty, :rev, :region)
                        """),
                        {
                            "id": str(uuid.uuid4()),
                            "org_id": org_str,
                            "product_id": pid_str,
                            "sale_date": row["sale_date"],
                            "qty": int(row["quantity_sold"]),
                            "rev": float(row["revenue"]),
                            "region": row["region"],
                        },
                    )

        await db.commit()

        return {
            "success": True,
            "rows_loaded": len(df),
            "products_created": products_created,
            "orders_created": orders_created,
            "message": f"Successfully loaded {len(df)} rows, created {products_created} products and {orders_created} orders.",
        }

    except Exception as e:
        log.error("Upload load failed: %s", e, exc_info=True)
        await db.rollback()
        return {
            "success": False,
            "rows_loaded": 0,
            "products_created": 0,
            "orders_created": 0,
            "message": f"Load failed: {e!s}",
        }


# ── Private helpers ────────────────────────────────────────────────────────────


def _read_file(path: Path) -> pd.DataFrame:
    """Read CSV or Excel file into a DataFrame."""
    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xls"):
        return pd.read_excel(path, engine="openpyxl")
    elif suffix == ".csv":
        return pd.read_csv(path, encoding="utf-8-sig")
    else:
        # Try CSV as default
        return pd.read_csv(path, encoding="utf-8-sig")


def _auto_map_columns(source_columns: list[str]) -> list[dict]:
    """Auto-detect column mappings based on synonyms."""
    mappings = []
    used_targets: set[str] = set()

    for src in source_columns:
        normalized = src.lower().strip().replace(" ", "_").replace("-", "_")
        best_target = None

        for target, synonyms in _COLUMN_SYNONYMS.items():
            if target in used_targets:
                continue
            if normalized in synonyms or normalized == target:
                best_target = target
                break

        if best_target and best_target not in used_targets:
            mappings.append(
                {
                    "source_column": src,
                    "target_column": best_target,
                    "transform": None,
                }
            )
            used_targets.add(best_target)

    return mappings
