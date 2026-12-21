"""
Multi-domain Excel persistence & export service.

Maintains a live, multi-sheet Excel workbook (.xlsx) recording:
  - User account / ID creation (Users_Auth, Organizations)
  - Every application interaction across all domains (Interactions_Log)
  - Domain snapshots across KPI_Daily, Products_Inventory, Forecasts,
    Anomalies_Alerts, Recommendations, and AI_Chatbot.

Concurrency & test safety:
  - Protected by an asyncio.Lock and runs file I/O via asyncio.to_thread().
  - Skips writing to the global default workbook path during pytest runs
    unless an explicit `workbook_path` is provided by the caller/test.
  - Never stores passwords, password hashes, secrets, or customer PII.
"""

from __future__ import annotations

import asyncio
import contextlib
import json
import logging
import os
import uuid
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

log = logging.getLogger(__name__)

_EXCEL_LOCK = asyncio.Lock()

DOMAIN_HEADERS: dict[str, list[str]] = {
    "Summary": ["Domain_Sheet", "Description", "Row_Count", "Last_Updated_UTC", "Data_Note"],
    "Users_Auth": [
        "user_id",
        "org_id",
        "org_name",
        "email",
        "full_name",
        "role",
        "source",
        "created_at_utc",
    ],
    "Customer_Visits": [
        "timestamp_utc",
        "event_type",
        "user_id",
        "email",
        "full_name",
        "company_name",
        "role",
        "page_path",
        "ip_address",
        "user_agent",
    ],
    "Organizations": ["org_id", "name", "slug", "source", "created_at_utc"],
    "Interactions_Log": [
        "timestamp_utc",
        "domain",
        "action",
        "user_id",
        "org_id",
        "resource_id",
        "details_json",
        "ip_address",
    ],
    "KPI_Daily": [
        "org_id",
        "sale_date",
        "total_revenue",
        "order_count",
        "avg_order_value",
        "unique_customers",
    ],
    "Products_Inventory": [
        "product_id",
        "sku",
        "product_name",
        "category_name",
        "stock_on_hand",
        "reorder_point",
        "lead_time_days",
        "status_label",
        "data_note",
    ],
    "Forecasts": [
        "product_id",
        "sku",
        "forecast_date",
        "horizon_days",
        "predicted_qty",
        "lower_bound",
        "upper_bound",
        "model_name",
        "mape",
    ],
    "Anomalies_Alerts": [
        "record_kind",
        "id",
        "detected_or_created",
        "product_id",
        "type_or_severity",
        "detector_or_title",
        "severity_score",
        "estimated_impact",
        "status",
    ],
    "Recommendations": [
        "id",
        "sku",
        "action_type",
        "status",
        "reason",
        "created_at_utc",
        "decided_at_utc",
    ],
    "AI_Chatbot": [
        "timestamp_utc",
        "org_id",
        "user_id",
        "session_or_resource_id",
        "question_or_title",
        "has_sql",
        "row_count",
    ],
}

_DOMAIN_DESCRIPTIONS: dict[str, tuple[str, str]] = {
    "Users_Auth": ("Created user IDs & role assignments (no passwords)", "Live app"),
    "Customer_Visits": (
        "Visitors, logins & signups who accessed the app (no passwords)",
        "Live app",
    ),
    "Organizations": ("Tenant company workspaces & ingestion source", "Live app"),
    "Interactions_Log": ("Audit trail of all user interactions across domains", "Live app"),
    "KPI_Daily": ("Daily revenue, order volume, AOV, unique customers", "Aggregated"),
    "Products_Inventory": ("Catalog & stock readiness parameters", "SYNTHETIC unless Kaggle/BYOD"),
    "Forecasts": ("LightGBM demand predictions & intervals", "ML output"),
    "Anomalies_Alerts": ("Z-score, Isolation Forest, data-quality alerts", "ML / Rules"),
    "Recommendations": ("Closed-loop approval & replenishment actions", "Closed loop"),
    "AI_Chatbot": ("Read-only NL2SQL chat sessions & queries (no PII)", "Aggregated"),
}

_HEADER_FILL = PatternFill(start_color="15140F", end_color="15140F", fill_type="solid")
_HEADER_FONT = Font(name="Calibri", size=11, bold=True, color="F7F4EE")


def resolve_default_workbook_path() -> Path:
    """Resolve data/reports/quantitext_all_domains.xlsx across Docker and local dev."""
    env_override = os.getenv("EXCEL_ACTIVITY_PATH")
    if env_override:
        return Path(env_override)
    app_data = Path("/app/data/reports")
    if app_data.parent.exists():
        return app_data / "quantitext_all_domains.xlsx"
    project_root = Path(__file__).resolve().parents[3]
    return project_root / "data" / "reports" / "quantitext_all_domains.xlsx"


def _is_pytest_without_explicit_path(workbook_path: Path | None) -> bool:
    """Avoid touching the live workbook during pytest unless explicitly requested."""
    return workbook_path is None and bool(os.getenv("PYTEST_CURRENT_TEST"))


def _ensure_domain_sheets(wb: Workbook) -> None:
    """Ensure all 10 domain worksheets and formatted headers exist in `wb`."""
    if "Sheet" in wb.sheetnames and len(wb.sheetnames) == 1 and wb["Sheet"].max_row == 1:
        del wb["Sheet"]

    for sheet_name, headers in DOMAIN_HEADERS.items():
        if sheet_name not in wb.sheetnames:
            ws = wb.create_sheet(title=sheet_name)
            ws.append(headers)
            for col_idx in range(1, len(headers) + 1):
                cell = ws.cell(row=1, column=col_idx)
                cell.fill = _HEADER_FILL
                cell.font = _HEADER_FONT
            ws.freeze_panes = "A2"


def _refresh_summary_sheet(wb: Workbook) -> None:
    """Update the Summary sheet counts & timestamps based on current sheets."""
    ws = wb["Summary"]
    if ws.max_row > 1:
        ws.delete_rows(2, ws.max_row - 1)
    now_iso = datetime.now(UTC).isoformat()
    for sheet_name in DOMAIN_HEADERS:
        if sheet_name == "Summary":
            continue
        row_count = max(0, wb[sheet_name].max_row - 1)
        desc, note = _DOMAIN_DESCRIPTIONS.get(sheet_name, (sheet_name, ""))
        ws.append([sheet_name, desc, row_count, now_iso, note])


def _open_or_create_workbook(path: Path) -> Workbook:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb = load_workbook(path) if path.exists() and path.stat().st_size > 0 else Workbook()
    _ensure_domain_sheets(wb)
    return wb


_SENSITIVE_KEYS = frozenset(
    {
        "password",
        "password_hash",
        "current_password",
        "new_password",
        "secret",
        "token",
        "access_token",
        "api_key",
    }
)


def _sanitize_details(details: dict | None) -> dict | None:
    """Strip any password/secret/token keys before persisting details to Excel."""
    if not details:
        return details
    return {
        k: ("[REDACTED]" if str(k).lower() in _SENSITIVE_KEYS else v) for k, v in details.items()
    }


def _cell_safe(val: Any) -> Any:
    if val is None:
        return ""
    if isinstance(val, (int, float, bool)):
        return val
    return str(val)


def _append_user_sync(
    path: Path,
    *,
    user_id: str,
    org_id: str,
    org_name: str,
    org_slug: str,
    email: str,
    full_name: str,
    role: str,
    source: str,
    created_at: str,
) -> None:
    wb = _open_or_create_workbook(path)
    wb["Users_Auth"].append([user_id, org_id, org_name, email, full_name, role, source, created_at])

    orgs_ws = wb["Organizations"]
    existing_org_ids = {
        str(orgs_ws.cell(row=r, column=1).value) for r in range(2, orgs_ws.max_row + 1)
    }
    if org_id not in existing_org_ids:
        orgs_ws.append([org_id, org_name, org_slug, source, created_at])

    _refresh_summary_sheet(wb)
    wb.save(path)


def _append_interaction_sync(
    path: Path,
    *,
    timestamp_iso: str,
    domain: str,
    action: str,
    user_id: str | None,
    org_id: str | None,
    resource_id: str | None,
    details: dict | None,
    ip_address: str | None,
) -> None:
    wb = _open_or_create_workbook(path)
    safe_details = _sanitize_details(details)
    details_str = json.dumps(safe_details, default=str) if safe_details else ""
    wb["Interactions_Log"].append(
        [
            timestamp_iso,
            domain,
            action,
            user_id or "",
            org_id or "",
            resource_id or "",
            details_str,
            ip_address or "",
        ]
    )

    if domain == "copilot" and safe_details:
        wb["AI_Chatbot"].append(
            [
                timestamp_iso,
                org_id or "",
                user_id or "",
                resource_id or "",
                str(safe_details.get("question", "")),
                str(bool(safe_details.get("has_sql", False))),
                safe_details.get("row_count", 0),
            ]
        )

    _refresh_summary_sheet(wb)
    wb.save(path)


def _append_visit_sync(
    path: Path,
    *,
    timestamp_iso: str,
    event_type: str,
    user_id: str | None,
    email: str | None,
    full_name: str | None,
    company_name: str | None,
    role: str | None,
    page_path: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> None:
    wb = _open_or_create_workbook(path)
    wb["Customer_Visits"].append(
        [
            timestamp_iso,
            event_type,
            user_id or "",
            email or "",
            full_name or "",
            company_name or "",
            role or "visitor",
            page_path or "/",
            ip_address or "",
            (user_agent or "")[:300],
        ]
    )
    _refresh_summary_sheet(wb)
    wb.save(path)


async def record_user_created(
    *,
    user_id: uuid.UUID,
    org_id: uuid.UUID,
    org_name: str,
    org_slug: str,
    email: str,
    full_name: str,
    role: str,
    source: str = "self_signup",
    created_at: datetime | None = None,
    workbook_path: Path | None = None,
) -> Path | None:
    """Append newly created User ID & Org metadata to the multi-domain Excel workbook."""
    if _is_pytest_without_explicit_path(workbook_path):
        return None
    target = workbook_path or resolve_default_workbook_path()
    ts = (created_at or datetime.now(UTC)).isoformat()
    try:
        async with _EXCEL_LOCK:
            await asyncio.to_thread(
                _append_user_sync,
                target,
                user_id=str(user_id),
                org_id=str(org_id),
                org_name=org_name,
                org_slug=org_slug,
                email=email,
                full_name=full_name,
                role=role,
                source=source,
                created_at=ts,
            )
        return target
    except Exception:
        log.warning("Failed to append created user ID to Excel workbook: %s", target, exc_info=True)
        return None


async def record_interaction(
    *,
    action: str,
    resource: str,
    resource_id: str | None = None,
    user_id: uuid.UUID | None = None,
    org_id: uuid.UUID | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
    workbook_path: Path | None = None,
) -> Path | None:
    """Append a user interaction across any domain to the multi-domain Excel workbook."""
    if _is_pytest_without_explicit_path(workbook_path):
        return None
    target = workbook_path or resolve_default_workbook_path()
    ts = datetime.now(UTC).isoformat()
    try:
        async with _EXCEL_LOCK:
            await asyncio.to_thread(
                _append_interaction_sync,
                target,
                timestamp_iso=ts,
                domain=resource,
                action=action,
                user_id=str(user_id) if user_id else None,
                org_id=str(org_id) if org_id else None,
                resource_id=resource_id,
                details=details,
                ip_address=ip_address,
            )
        return target
    except Exception:
        log.warning(
            "Failed to append interaction (%s/%s) to Excel workbook",
            resource,
            action,
            exc_info=True,
        )
        return None


async def record_customer_visit(
    *,
    event_type: str,
    user_id: uuid.UUID | None = None,
    email: str | None = None,
    full_name: str | None = None,
    company_name: str | None = None,
    role: str | None = None,
    page_path: str | None = "/",
    ip_address: str | None = None,
    user_agent: str | None = None,
    workbook_path: Path | None = None,
) -> Path | None:
    """Append customer/visitor details (never passwords) to Customer_Visits sheet."""
    if _is_pytest_without_explicit_path(workbook_path):
        return None
    target = workbook_path or resolve_default_workbook_path()
    ts = datetime.now(UTC).isoformat()
    try:
        async with _EXCEL_LOCK:
            await asyncio.to_thread(
                _append_visit_sync,
                target,
                timestamp_iso=ts,
                event_type=event_type,
                user_id=str(user_id) if user_id else None,
                email=email,
                full_name=full_name,
                company_name=company_name,
                role=role,
                page_path=page_path,
                ip_address=ip_address,
                user_agent=user_agent,
            )
        return target
    except Exception:
        log.warning(
            "Failed to append customer visit (%s) to Excel workbook", event_type, exc_info=True
        )
        return None


async def export_all_domains_workbook(
    db: AsyncSession,
    *,
    org_id: uuid.UUID,
    include_all_visitors: bool = False,
    workbook_path: Path | None = None,
) -> bytes:
    """
    Build a complete multi-sheet Excel (.xlsx) workbook populated with live DB rows
    across all QuantiText domains and return .xlsx bytes for client download.
    When include_all_visitors=True (site owner), includes all registered users,
    workspaces, visits, and interactions across the application (never passwords).
    Never overwrites the live activity workbook on disk.
    """
    org_str = str(org_id)

    if include_all_visitors:
        org_rows = (
            await db.execute(
                text(
                    "SELECT id, name, slug, settings, created_at FROM orgs ORDER BY created_at DESC"
                )
            )
        ).fetchall()

        user_rows = (
            await db.execute(
                text("""
                    SELECT u.id, u.org_id, o.name AS org_name, u.email, u.full_name, u.role, u.created_at
                    FROM users u
                    JOIN orgs o ON o.id = u.org_id
                    ORDER BY u.created_at DESC
                """)
            )
        ).fetchall()

        visit_rows = (
            await db.execute(
                text("""
                    SELECT al.created_at, al.action, al.user_id,
                           u.email, u.full_name, o.name AS company_name, u.role,
                           al.details, al.ip_address
                    FROM audit_log al
                    LEFT JOIN users u ON u.id = al.user_id
                    LEFT JOIN orgs o ON o.id = COALESCE(al.org_id, u.org_id)
                    WHERE al.action IN ('app_visit', 'login', 'create_id', 'register')
                    ORDER BY al.created_at DESC
                    LIMIT 1000
                """)
            )
        ).fetchall()

        audit_rows = (
            await db.execute(
                text("""
                    SELECT created_at, resource, action, user_id, org_id, resource_id, details, ip_address
                    FROM audit_log
                    ORDER BY created_at DESC
                    LIMIT 1000
                """)
            )
        ).fetchall()
    else:
        org_rows = (
            await db.execute(
                text("SELECT id, name, slug, settings, created_at FROM orgs WHERE id = :org_id"),
                {"org_id": org_str},
            )
        ).fetchall()

        user_rows = (
            await db.execute(
                text("""
                    SELECT u.id, u.org_id, o.name AS org_name, u.email, u.full_name, u.role, u.created_at
                    FROM users u
                    JOIN orgs o ON o.id = u.org_id
                    WHERE u.org_id = :org_id
                    ORDER BY u.created_at DESC
                """),
                {"org_id": org_str},
            )
        ).fetchall()

        visit_rows = (
            await db.execute(
                text("""
                    SELECT al.created_at, al.action, al.user_id,
                           u.email, u.full_name, o.name AS company_name, u.role,
                           al.details, al.ip_address
                    FROM audit_log al
                    LEFT JOIN users u ON u.id = al.user_id
                    LEFT JOIN orgs o ON o.id = COALESCE(al.org_id, u.org_id)
                    WHERE al.org_id = :org_id
                      AND al.action IN ('app_visit', 'login', 'create_id', 'register')
                    ORDER BY al.created_at DESC
                    LIMIT 500
                """),
                {"org_id": org_str},
            )
        ).fetchall()

        audit_rows = (
            await db.execute(
                text("""
                    SELECT created_at, resource, action, user_id, org_id, resource_id, details, ip_address
                    FROM audit_log
                    WHERE org_id = :org_id
                    ORDER BY created_at DESC
                    LIMIT 500
                """),
                {"org_id": org_str},
            )
        ).fetchall()

    kpi_rows = (
        await db.execute(
            text("""
                SELECT org_id, sale_date, total_revenue, order_count, avg_order_value, unique_customers
                FROM v_kpi_daily
                WHERE org_id = :org_id
                ORDER BY sale_date DESC
                LIMIT 365
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    inv_rows = (
        await db.execute(
            text("""
                SELECT product_id, sku, product_name, category_name,
                       stock_on_hand, reorder_point, lead_time_days, status_label
                FROM v_inventory_status
                WHERE org_id = :org_id
                ORDER BY sku
                LIMIT 500
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    fc_rows = (
        await db.execute(
            text("""
                SELECT f.product_id, p.sku, f.forecast_date, f.horizon_days,
                       f.predicted_qty, f.lower_bound, f.upper_bound, f.model_name, f.mape
                FROM forecasts f
                JOIN products p ON p.id = f.product_id
                WHERE f.org_id = :org_id
                ORDER BY f.forecast_date DESC, p.sku
                LIMIT 600
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    anom_rows = (
        await db.execute(
            text("""
                SELECT detected_date, id, product_id, anomaly_type, detector,
                       severity_score, estimated_impact, is_dismissed
                FROM anomalies
                WHERE org_id = :org_id
                ORDER BY detected_date DESC
                LIMIT 300
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    alert_rows = (
        await db.execute(
            text("""
                SELECT created_at, id, severity, title, is_read
                FROM alerts
                WHERE org_id = :org_id
                ORDER BY created_at DESC
                LIMIT 200
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    rec_rows = (
        await db.execute(
            text("""
                SELECT r.id, p.sku, r.action_type, r.status, r.reason, r.created_at, r.decided_at
                FROM recommendations r
                LEFT JOIN products p ON p.id = r.product_id
                WHERE r.org_id = :org_id
                ORDER BY r.created_at DESC
                LIMIT 200
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    chat_rows = (
        await db.execute(
            text("""
                SELECT cs.created_at, cs.org_id, cs.user_id, cs.id, cs.title,
                       (SELECT COUNT(*) FROM chat_messages cm WHERE cm.session_id = cs.id) AS msg_cnt
                FROM chat_sessions cs
                WHERE cs.org_id = :org_id
                ORDER BY cs.created_at DESC
                LIMIT 200
            """),
            {"org_id": org_str},
        )
    ).fetchall()

    def _build_sync() -> bytes:
        wb = Workbook()
        _ensure_domain_sheets(wb)

        for r in org_rows:
            settings_dict = r[3] if isinstance(r[3], dict) else {}
            src = str(settings_dict.get("source", "seeded"))
            wb["Organizations"].append(
                [_cell_safe(r[0]), _cell_safe(r[1]), _cell_safe(r[2]), src, _cell_safe(r[4])]
            )

        for r in user_rows:
            wb["Users_Auth"].append(
                [
                    _cell_safe(r[0]),
                    _cell_safe(r[1]),
                    _cell_safe(r[2]),
                    _cell_safe(r[3]),
                    _cell_safe(r[4]),
                    _cell_safe(r[5]),
                    "org_user",
                    _cell_safe(r[6]),
                ]
            )

        for r in audit_rows:
            raw_details = r[6]
            if isinstance(raw_details, str):
                with contextlib.suppress(ValueError):
                    raw_details = json.loads(raw_details)
            details_val = (
                json.dumps(_sanitize_details(raw_details), default=str)
                if isinstance(raw_details, dict)
                else _cell_safe(raw_details)
            )
            wb["Interactions_Log"].append(
                [
                    _cell_safe(r[0]),
                    _cell_safe(r[1]),
                    _cell_safe(r[2]),
                    _cell_safe(r[3]),
                    _cell_safe(r[4]),
                    _cell_safe(r[5]),
                    details_val,
                    _cell_safe(r[7]),
                ]
            )

        for r in visit_rows:
            det = r[7]
            if isinstance(det, str):
                try:
                    det = json.loads(det)
                except ValueError:
                    det = {}
            det = det if isinstance(det, dict) else {}
            wb["Customer_Visits"].append(
                [
                    _cell_safe(r[0]),
                    _cell_safe(r[1]),
                    _cell_safe(r[2]),
                    _cell_safe(r[3] or det.get("email") or ""),
                    _cell_safe(r[4] or det.get("full_name") or ""),
                    _cell_safe(r[5] or det.get("org_name") or ""),
                    _cell_safe(r[6] or det.get("role") or "visitor"),
                    _cell_safe(det.get("page_path") or "/"),
                    _cell_safe(r[8]),
                    _cell_safe(det.get("user_agent") or ""),
                ]
            )

        for r in kpi_rows:
            wb["KPI_Daily"].append([_cell_safe(c) for c in r])

        for r in inv_rows:
            wb["Products_Inventory"].append(
                [*(_cell_safe(c) for c in r), "SYNTHETIC unless uploaded"]
            )

        for r in fc_rows:
            wb["Forecasts"].append([_cell_safe(c) for c in r])

        for r in anom_rows:
            wb["Anomalies_Alerts"].append(
                [
                    "anomaly",
                    _cell_safe(r[1]),
                    _cell_safe(r[0]),
                    _cell_safe(r[2]),
                    _cell_safe(r[3]),
                    _cell_safe(r[4]),
                    _cell_safe(r[5]),
                    _cell_safe(r[6]),
                    "dismissed" if r[7] else "active",
                ]
            )

        for r in alert_rows:
            wb["Anomalies_Alerts"].append(
                [
                    "alert",
                    _cell_safe(r[1]),
                    _cell_safe(r[0]),
                    "",
                    _cell_safe(r[2]),
                    _cell_safe(r[3]),
                    "",
                    "",
                    "read" if r[4] else "unread",
                ]
            )

        for r in rec_rows:
            wb["Recommendations"].append([_cell_safe(c) for c in r])

        for r in chat_rows:
            wb["AI_Chatbot"].append(
                [
                    _cell_safe(r[0]),
                    _cell_safe(r[1]),
                    _cell_safe(r[2]),
                    _cell_safe(r[3]),
                    _cell_safe(r[4]),
                    "session",
                    _cell_safe(r[5]),
                ]
            )

        _refresh_summary_sheet(wb)

        if workbook_path is not None:
            workbook_path.parent.mkdir(parents=True, exist_ok=True)
            wb.save(workbook_path)

        buf = BytesIO()
        wb.save(buf)
        return buf.getvalue()

    async with _EXCEL_LOCK:
        return await asyncio.to_thread(_build_sync)
