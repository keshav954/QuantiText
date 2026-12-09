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
import re
import uuid
import warnings
import zipfile
from datetime import UTC
from pathlib import Path, PurePosixPath

import pandas as pd
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ValidationError

log = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MB hard cap
ALLOWED_EXTENSIONS = {".csv", ".xlsx"}
_SAFE_STORED_FILENAME_RE = re.compile(r"^[a-f0-9]{32}_[A-Za-z0-9._-]+\.(csv|xlsx)$")
_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def _get_upload_dir() -> Path:
    """Return base upload directory, creating it if necessary."""
    if os.getenv("UPLOAD_DIR"):
        p = Path(os.environ["UPLOAD_DIR"])
    elif Path("/app/data").exists():
        p = Path("/app/data/uploads")
    else:
        p = Path("data/uploads")
    p.mkdir(parents=True, exist_ok=True)
    return p


def _get_org_upload_dir(org_id: uuid.UUID) -> Path:
    """Return tenant-isolated upload directory for a specific organization."""
    org_dir = _get_upload_dir() / str(org_id)
    org_dir.mkdir(parents=True, exist_ok=True)
    return org_dir


def _sanitize_original_filename(raw_name: str) -> tuple[str, str]:
    """Strip paths and unsafe characters, enforcing allowed CSV/XLSX extensions."""
    leaf = PurePosixPath((raw_name or "upload.csv").replace("\\", "/")).name
    stem = re.sub(r"[^A-Za-z0-9._-]", "_", Path(leaf).stem).strip("._-") or "upload"
    suffix = Path(leaf).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only .csv and .xlsx files are permitted.")
    return f"{stem[:80]}{suffix}", suffix


def _validate_upload_bytes(content: bytes, suffix: str) -> None:
    """Verify non-empty size bounds and magic-byte/encoding consistency."""
    if not content:
        raise ValidationError("Uploaded file is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise ValidationError(
            f"File exceeds the maximum allowed size of {MAX_UPLOAD_BYTES // (1024 * 1024)} MB."
        )
    if suffix == ".xlsx":
        if not (content.startswith(b"PK\x03\x04") or content.startswith(b"PK\x05\x06")):
            raise ValidationError("Invalid .xlsx file signature.")
    elif suffix == ".csv":
        if b"\x00" in content[:8192]:
            raise ValidationError("Binary content is not allowed in .csv uploads.")
        try:
            content[:8192].decode("utf-8-sig")
        except UnicodeDecodeError:
            try:
                content[:8192].decode("latin-1")
            except UnicodeDecodeError as exc:
                raise ValidationError("CSV file must use UTF-8 or Latin-1 text encoding.") from exc


def _resolve_org_upload_path(org_id: uuid.UUID, filename: str) -> Path:
    """Resolve and strictly confine a stored upload filename to the caller's org directory."""
    if not filename or not _SAFE_STORED_FILENAME_RE.match(filename):
        raise ValidationError("Invalid uploaded filename reference.")

    org_dir = _get_org_upload_dir(org_id).resolve()
    candidate = (org_dir / filename).resolve()
    if not candidate.is_relative_to(org_dir):
        raise ValidationError("Access outside organization upload directory is forbidden.")
    if not candidate.is_file():
        raise NotFoundError("Uploaded file", filename)
    return candidate


def _neutralize_formula(value: object) -> object:
    """Neutralize spreadsheet formula triggers in exported/previewed string cells."""
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return f"'{value}"
    return value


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


# ── Public API ─────────────────────────────────────────────────────────────────


async def save_upload(org_id: uuid.UUID, filename: str, content: bytes) -> str:
    """Validate and save an uploaded file inside the org's isolated upload directory."""
    clean_name, suffix = _sanitize_original_filename(filename)
    _validate_upload_bytes(content, suffix)
    org_dir = _get_org_upload_dir(org_id)
    safe_name = f"{uuid.uuid4().hex}_{clean_name}"
    path = org_dir / safe_name
    path.write_bytes(content)
    log.info("Saved upload for org=%s: %s (%d bytes)", org_id, safe_name, len(content))
    return safe_name


async def preview_upload(org_id: uuid.UUID, filename: str) -> dict:
    """
    Read an uploaded file owned by org_id and auto-detect column mappings.
    Returns detected columns, suggested mappings, and sample rows.
    """
    path = _resolve_org_upload_path(org_id, filename)
    df = _read_file(path)

    # Auto-detect mappings
    detected = [str(c) for c in df.columns]
    mappings = _auto_map_columns(detected)

    # Sample rows with spreadsheet formula neutralization
    raw_sample = df.head(5).fillna("").to_dict(orient="records")
    sample = [{str(k): _neutralize_formula(v) for k, v in row.items()} for row in raw_sample]

    return {
        "filename": filename,
        "row_count": len(df),
        "detected_columns": detected,
        "suggested_mappings": mappings,
        "sample_rows": sample,
    }


async def validate_upload(org_id: uuid.UUID, filename: str, mappings: list[dict]) -> dict:
    """
    Validate the org-owned uploaded data against the target schema.
    Returns validation results with error details.
    """
    path = _resolve_org_upload_path(org_id, filename)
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

    Creates products, synthetic baseline inventory rows, customers, orders, order_items,
    and daily_sales (with region when country is mapped).
    """
    path = _resolve_org_upload_path(org_id, filename)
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
        df["invoice_date"] = pd.Timestamp.now(tz=UTC)

    # Ensure timezone-aware UTC timestamps for PostgreSQL DateTime(timezone=True)
    if getattr(df["invoice_date"].dt, "tz", None) is None:
        df["invoice_date"] = df["invoice_date"].dt.tz_localize(UTC)
    else:
        df["invoice_date"] = df["invoice_date"].dt.tz_convert(UTC)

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

        # Create/resolve products and initialize baseline synthetic inventory for new SKUs
        product_ids_by_sku: dict[str, str] = {}
        if "sku" in df.columns:
            unique_skus = (
                df[["sku", "product_name"]].drop_duplicates(subset=["sku"])
                if "product_name" in df.columns
                else df[["sku"]].drop_duplicates()
            )
            for _, row in unique_skus.iterrows():
                sku = str(row.get("sku", "")).strip()[:50]
                if not sku:
                    continue

                existing = await db.execute(
                    text("SELECT id FROM products WHERE org_id = :org_id AND sku = :sku LIMIT 1"),
                    {"org_id": org_str, "sku": sku},
                )
                existing_row = existing.first()
                if existing_row:
                    product_ids_by_sku[sku] = str(existing_row[0])
                    continue

                prod_id = str(uuid.uuid4())
                name = str(row.get("product_name") or sku)[:200]
                price = float(df[df["sku"].astype(str).str.strip() == sku]["unit_price"].median())

                await db.execute(
                    text("""
                        INSERT INTO products (id, org_id, sku, name, unit_price, is_active)
                        VALUES (:id, :org_id, :sku, :name, :price, TRUE)
                    """),
                    {"id": prod_id, "org_id": org_str, "sku": sku, "name": name, "price": price},
                )
                await db.execute(
                    text("""
                        INSERT INTO inventory
                            (id, org_id, product_id, stock_on_hand, reorder_point, lead_time_days, min_order_qty, unit_cost, holding_cost_pct)
                        VALUES
                            (:id, :org_id, :product_id, 100, 25, 7, 20, :unit_cost, 0.20)
                        ON CONFLICT (product_id) DO NOTHING
                    """),
                    {
                        "id": str(uuid.uuid4()),
                        "org_id": org_str,
                        "product_id": prod_id,
                        "unit_cost": round(price * 0.6, 2) if price > 0 else 10.0,
                    },
                )
                product_ids_by_sku[sku] = prod_id
                products_created += 1

        # Create/resolve customers if customer_id is mapped
        customer_ids_by_code: dict[str, str] = {}
        if "customer_id" in df.columns:
            has_country = "country" in df.columns
            unique_custs = (
                df[["customer_id", "country"]]
                .dropna(subset=["customer_id"])
                .drop_duplicates(subset=["customer_id"])
                if has_country
                else df[["customer_id"]].dropna(subset=["customer_id"]).drop_duplicates()
            )
            for _, row in unique_custs.iterrows():
                code = str(row["customer_id"]).strip()[:100]
                if not code:
                    continue
                existing_cust = await db.execute(
                    text(
                        "SELECT id FROM customers WHERE org_id = :org_id AND customer_code = :code LIMIT 1"
                    ),
                    {"org_id": org_str, "code": code},
                )
                cust_row = existing_cust.first()
                if cust_row:
                    customer_ids_by_code[code] = str(cust_row[0])
                    continue

                cust_uuid = str(uuid.uuid4())
                country_val = (
                    str(row["country"]).strip()[:100]
                    if has_country and pd.notna(row.get("country"))
                    else None
                )
                await db.execute(
                    text("""
                        INSERT INTO customers (id, org_id, customer_code, country, region)
                        VALUES (:id, :org_id, :code, :country, :region)
                    """),
                    {
                        "id": cust_uuid,
                        "org_id": org_str,
                        "code": code,
                        "country": country_val,
                        "region": country_val,
                    },
                )
                customer_ids_by_code[code] = cust_uuid

        # Create orders and order_items (skip duplicates when appending)
        if "invoice_no" in df.columns:
            for invoice_no, group in df.groupby("invoice_no"):
                inv_str = str(invoice_no).strip()[:50]
                if not inv_str:
                    continue

                existing_order = await db.execute(
                    text(
                        "SELECT id FROM orders WHERE org_id = :org_id AND invoice_no = :inv LIMIT 1"
                    ),
                    {"org_id": org_str, "inv": inv_str},
                )
                if existing_order.first():
                    continue

                inv_date = group["invoice_date"].iloc[0].to_pydatetime()
                total = float((group["quantity"] * group["unit_price"]).sum())
                cust_uuid = None
                if "customer_id" in group.columns:
                    raw_cid = (
                        group["customer_id"].dropna().iloc[0]
                        if group["customer_id"].notna().any()
                        else None
                    )
                    if raw_cid is not None:
                        cust_uuid = customer_ids_by_code.get(str(raw_cid).strip()[:100])

                order_id = str(uuid.uuid4())
                await db.execute(
                    text("""
                        INSERT INTO orders (id, org_id, customer_id, invoice_no, invoice_date, total_amount)
                        VALUES (:id, :org_id, :customer_id, :invoice_no, :invoice_date, :total)
                    """),
                    {
                        "id": order_id,
                        "org_id": org_str,
                        "customer_id": cust_uuid,
                        "invoice_no": inv_str,
                        "invoice_date": inv_date,
                        "total": total,
                    },
                )
                for _, item_row in group.iterrows():
                    sku_val = (
                        str(item_row["sku"]).strip()[:50]
                        if "sku" in group.columns and pd.notna(item_row.get("sku"))
                        else None
                    )
                    prod_uuid = product_ids_by_sku.get(sku_val) if sku_val else None
                    qty_val = int(item_row["quantity"])
                    price_val = float(item_row["unit_price"])
                    await db.execute(
                        text("""
                            INSERT INTO order_items (id, order_id, product_id, quantity, unit_price, line_total)
                            VALUES (:id, :order_id, :product_id, :quantity, :unit_price, :line_total)
                        """),
                        {
                            "id": str(uuid.uuid4()),
                            "order_id": order_id,
                            "product_id": prod_uuid,
                            "quantity": qty_val,
                            "unit_price": price_val,
                            "line_total": round(qty_val * price_val, 2),
                        },
                    )
                orders_created += 1

        # Aggregate into daily_sales (including region when country is mapped)
        if "sku" in df.columns:
            df["sale_date"] = df["invoice_date"].dt.date
            df["revenue"] = df["quantity"] * df["unit_price"]
            df["region_val"] = (
                df["country"].fillna("Unknown").astype(str).str.strip().str.slice(0, 100)
                if "country" in df.columns
                else None
            )

            group_cols = (
                ["sale_date", "sku", "region_val"]
                if "country" in df.columns
                else ["sale_date", "sku"]
            )
            daily = (
                df.groupby(group_cols, dropna=False)
                .agg(quantity_sold=("quantity", "sum"), revenue=("revenue", "sum"))
                .reset_index()
            )

            for _, row in daily.iterrows():
                sku_key = str(row["sku"]).strip()[:50]
                prod_uuid = product_ids_by_sku.get(sku_key)
                if not prod_uuid:
                    continue
                region_val = row["region_val"] if "country" in df.columns else None

                existing_ds = await db.execute(
                    text("""
                        SELECT id FROM daily_sales
                        WHERE org_id = :org_id AND product_id = :product_id
                          AND sale_date = :sale_date
                          AND COALESCE(region, '') = COALESCE(:region, '')
                        LIMIT 1
                    """),
                    {
                        "org_id": org_str,
                        "product_id": prod_uuid,
                        "sale_date": row["sale_date"],
                        "region": region_val,
                    },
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
                            "product_id": prod_uuid,
                            "sale_date": row["sale_date"],
                            "qty": int(row["quantity_sold"]),
                            "rev": float(row["revenue"]),
                            "region": region_val,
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
            "message": "Upload load failed due to a format or constraint error. Please check your file and mappings.",
        }


# ── Private helpers ────────────────────────────────────────────────────────────


def _parse_dates(series: pd.Series) -> pd.Series:
    """Parse ISO timestamps cleanly without dayfirst warnings, falling back to dayfirst for UK/EU strings."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        parsed = pd.to_datetime(series, errors="coerce", format="ISO8601")
        missing = parsed.isna() & series.notna()
        if missing.any():
            fallback = pd.to_datetime(series[missing], errors="coerce", dayfirst=True)
            parsed.loc[missing] = fallback
        return parsed


def _read_file(path: Path) -> pd.DataFrame:
    """Read validated CSV or XLSX file into a DataFrame safely."""
    suffix = path.suffix.lower()
    try:
        if suffix == ".xlsx":
            return pd.read_excel(path, engine="openpyxl")
        if suffix == ".csv":
            return pd.read_csv(path, encoding="utf-8-sig")
        raise ValidationError("Unsupported upload file extension.")
    except ValidationError:
        raise
    except (
        UnicodeDecodeError,
        pd.errors.ParserError,
        pd.errors.EmptyDataError,
        zipfile.BadZipFile,
        ValueError,
        OSError,
    ) as exc:
        log.warning("Failed parsing upload %s: %s", path.name, exc)
        raise ValidationError(
            "Unable to parse uploaded file. Ensure it is a valid CSV or XLSX spreadsheet."
        ) from exc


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
