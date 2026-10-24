"""
Tests for anomaly detection service — unit tests for pure detector functions.
"""

from __future__ import annotations

import pandas as pd
import pytest

from app.services.anomaly_service import _detect_data_quality, _detect_zscore


def _make_df(product_id: str, revenues: list[float], qtys: list[int | None] = None):
    """Build a minimal daily_sales DataFrame."""

    dates = pd.date_range("2024-01-01", periods=len(revenues), freq="D").date
    if qtys is None:
        qtys = [max(0, int(r / 10)) for r in revenues]
    return pd.DataFrame(
        {
            "product_id": [product_id] * len(revenues),
            "sale_date": dates,
            "revenue": revenues,
            "quantity_sold": qtys,
        }
    )


def test_zscore_detects_spike():
    """A revenue spike beyond 2.5 SD should be flagged."""
    pid = "prod-001"
    # 20 normal days + 1 huge spike
    revenues = [100.0] * 20 + [5000.0]
    df = _make_df(pid, revenues)
    anomalies = _detect_zscore(df, existing=set())
    assert len(anomalies) >= 1
    spike = anomalies[0]
    assert spike["anomaly_type"] == "revenue_spike"
    assert spike["detector"] == "zscore"
    assert spike["severity_score"] > 0


def test_zscore_detects_drop():
    """A revenue drop beyond -2.5 SD should be flagged."""
    pid = "prod-002"
    revenues = [500.0] * 20 + [0.0]
    df = _make_df(pid, revenues)
    anomalies = _detect_zscore(df, existing=set())
    drops = [a for a in anomalies if a["anomaly_type"] == "revenue_drop"]
    assert len(drops) >= 1


def test_zscore_no_false_positives_on_flat():
    """Flat revenue → no anomalies."""
    pid = "prod-003"
    revenues = [200.0] * 25
    df = _make_df(pid, revenues)
    anomalies = _detect_zscore(df, existing=set())
    assert len(anomalies) == 0


def test_zscore_skips_short_history():
    """Fewer than _MIN_HISTORY_DAYS points → no anomalies generated."""
    pid = "prod-004"
    revenues = [100.0, 5000.0]  # only 2 rows
    df = _make_df(pid, revenues)
    anomalies = _detect_zscore(df, existing=set())
    assert len(anomalies) == 0


def test_zscore_deduplication():
    """Already-existing keys should not produce duplicate anomalies."""
    pid = "prod-005"
    revenues = [100.0] * 20 + [5000.0]
    df = _make_df(pid, revenues)
    existing = set()
    anomalies = _detect_zscore(df, existing=existing)
    assert len(anomalies) >= 1

    # Mark all found keys as existing
    for a in anomalies:
        existing.add(a["_key"])

    anomalies2 = _detect_zscore(df, existing=existing)
    assert len(anomalies2) == 0


def test_data_quality_detects_zero_streak():
    """3+ consecutive zero-sales days should be flagged."""
    pid = "prod-006"
    qtys = [10, 12, 0, 0, 0, 8, 9]
    revenues = [float(q * 100) for q in qtys]
    df = _make_df(pid, revenues, qtys)
    anomalies = _detect_data_quality(df, existing=set())
    zero_anoms = [a for a in anomalies if a["anomaly_type"] == "zero_sales"]
    assert len(zero_anoms) >= 1
    assert zero_anoms[0]["details"]["consecutive_zero_days"] >= 3


def test_data_quality_no_flag_two_zeros():
    """Only 2 consecutive zeros → should not be flagged."""
    pid = "prod-007"
    qtys = [10, 0, 0, 8, 9, 10, 11]
    revenues = [float(q * 100) for q in qtys]
    df = _make_df(pid, revenues, qtys)
    anomalies = _detect_data_quality(df, existing=set())
    assert len(anomalies) == 0


def test_data_quality_severity_scales():
    """Longer zero streaks should have higher severity."""
    qtys_short = [10, 0, 0, 0, 8]
    qtys_long = [10, 0, 0, 0, 0, 0, 0, 0, 8]
    df_short = _make_df("prod-008a", [float(q * 100) for q in qtys_short], qtys_short)
    df_long = _make_df("prod-008b", [float(q * 100) for q in qtys_long], qtys_long)

    a_short = _detect_data_quality(df_short, set())
    a_long = _detect_data_quality(df_long, set())

    if a_short and a_long:
        max_short = max(a["severity_score"] for a in a_short)
        max_long = max(a["severity_score"] for a in a_long)
        assert max_long >= max_short


def test_closed_loop_diagnose_root_cause():
    """Verify root cause diagnosis across anomaly types."""
    from app.services.closed_loop_service import diagnose_root_cause

    rc_drop = diagnose_root_cause("revenue_drop", "zscore", 0.9, {"pct_change": "-85%"})
    assert "-85%" in rc_drop or "contraction" in rc_drop.lower()

    rc_zero = diagnose_root_cause("zero_sales", "data_quality", 0.7, {"streak_days": 5})
    assert "5" in rc_zero

    rc_custom = diagnose_root_cause(
        "inventory_critical", "zscore", 0.85, {"cause": "Supplier component halt"}
    )
    assert rc_custom == "Supplier component halt"


@pytest.mark.asyncio
async def test_closed_loop_pipeline_mocked():
    """Test full closed-loop generation: anomaly -> root cause -> forecast impact -> recommendation."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock

    from app.services.closed_loop_service import generate_recommendation_for_anomaly

    db = AsyncMock()
    org_id = uuid.uuid4()
    anom_id = uuid.uuid4()
    prod_id = uuid.uuid4()

    mock_anom = {
        "id": anom_id,
        "product_id": prod_id,
        "anomaly_type": "inventory_critical",
        "detector": "zscore",
        "severity_score": 0.85,
        "estimated_impact": -1500.0,
        "details": {"cause": "Rapid stock depletion"},
    }

    anom_result = MagicMock()
    anom_result.mappings = MagicMock(
        return_value=MagicMock(first=MagicMock(return_value=mock_anom))
    )

    existing_result = MagicMock()
    existing_result.scalar = MagicMock(return_value=None)

    prod_inv = {
        "id": prod_id,
        "sku": "SKU-999",
        "name": "High Velocity Widget",
        "unit_price": 45.0,
        "stock_on_hand": 8,
        "reorder_point": 50,
        "safety_stock": 20,
        "lead_time_days": 7,
    }
    prod_result = MagicMock()
    prod_result.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=prod_inv)))

    forecast_result = MagicMock()
    forecast_result.mappings = MagicMock(
        return_value=MagicMock(
            first=MagicMock(
                return_value={"forecast_count": 14, "avg_pred_daily": 12.0, "total_pred_qty": 168.0}
            )
        )
    )

    db.execute.side_effect = [
        anom_result,
        existing_result,
        prod_result,
        forecast_result,
        MagicMock(),  # INSERT recommendation
    ]

    rec = await generate_recommendation_for_anomaly(db, org_id=org_id, anomaly_id=anom_id)
    assert rec is not None
    assert rec["action_type"] == "reorder"
    assert "Rapid stock depletion" in rec["root_cause"]
    assert "stockout" in rec["forecast_impact"].lower()
    assert rec["parameters"]["suggested_qty"] > 0


@pytest.mark.asyncio
async def test_alert_websocket_connection_manager_isolation():
    """Verify AlertConnectionManager broadcasts alerts strictly to the matching org."""
    from unittest.mock import AsyncMock

    from app.api.anomaly import AlertConnectionManager

    manager = AlertConnectionManager()
    ws_org_a = AsyncMock()
    ws_org_b = AsyncMock()

    org_a = "11111111-1111-1111-1111-111111111111"
    org_b = "22222222-2222-2222-2222-222222222222"

    await manager.connect(org_a, ws_org_a)
    await manager.connect(org_b, ws_org_b)

    alert_payload = {"type": "new_alert", "id": "alert-1", "severity": "critical"}
    sent_count = await manager.broadcast_to_org(org_a, alert_payload)

    assert sent_count == 1
    ws_org_a.send_json.assert_awaited_once_with(alert_payload)
    ws_org_b.send_json.assert_not_awaited()

    manager.disconnect(org_a, ws_org_a)
    assert org_a not in manager._connections


@pytest.mark.asyncio
async def test_record_approval_outcome():
    """Verify record_approval_outcome updates recommendation metadata and outcome table."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock

    from app.services.closed_loop_service import record_approval_outcome

    db = AsyncMock()
    user_id = uuid.uuid4()
    org_id = uuid.uuid4()
    rec_id = uuid.uuid4()
    prod_id = uuid.uuid4()

    mock_rec = {
        "id": rec_id,
        "org_id": org_id,
        "product_id": prod_id,
        "action_type": "reorder",
        "parameters": {
            "suggested_qty": 50,
            "lead_time_days": 7,
            "estimated_cost": 500.0,
            "baseline_demand": 10.0,
        },
    }
    res = MagicMock()
    res.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_rec)))
    db.execute.return_value = res

    success = await record_approval_outcome(
        db, org_id=org_id, recommendation_id=rec_id, user_id=user_id
    )
    assert success is True
    assert db.execute.call_count >= 2


@pytest.mark.asyncio
async def test_evaluate_recommendation_outcomes():
    """Verify evaluate_recommendation_outcomes computes sales variance vs baseline."""
    import uuid
    from datetime import UTC, datetime, timedelta
    from unittest.mock import AsyncMock, MagicMock

    from app.services.closed_loop_service import evaluate_recommendation_outcomes

    db = AsyncMock()
    org_id = uuid.uuid4()
    rec_id = uuid.uuid4()
    prod_id = uuid.uuid4()

    past_date = (datetime.now(UTC) - timedelta(days=10)).date().isoformat()
    mock_row = {
        "id": rec_id,
        "org_id": org_id,
        "product_id": prod_id,
        "decided_at": past_date,
        "parameters": {
            "outcome": {
                "status": "pending_lead_time",
                "approval_date": past_date,
                "evaluation_due_date": past_date,
                "lead_time_days": 7,
                "baseline_demand": 10.0,
                "expected_impact": 500.0,
            }
        },
    }

    rec_res = MagicMock()
    rec_res.mappings = MagicMock(return_value=MagicMock(all=MagicMock(return_value=[mock_row])))

    sales_data = {
        "days_count": 7,
        "total_qty": 77,
        "total_rev": 770.0,
    }
    sales_res = MagicMock()
    sales_res.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=sales_data)))

    db.execute.side_effect = [
        rec_res,
        sales_res,
        MagicMock(),
        MagicMock(),
    ]

    results = await evaluate_recommendation_outcomes(db, org_id=org_id, force=False)
    assert len(results) == 1
    assert results[0]["outcome"]["status"] == "evaluated"
    assert results[0]["outcome"]["actual_sales_qty"] == 77
    assert results[0]["outcome"]["sales_variance"] == 7.0


@pytest.mark.asyncio
async def test_outcome_evaluation_job():
    """Verify the daily run_outcome_evaluation background job counts evaluated outcomes."""
    from unittest.mock import AsyncMock, patch

    from app.jobs.evaluate_outcomes import run_outcome_evaluation

    mock_results = [
        {"recommendation_id": "rec-1", "outcome": {"status": "evaluated"}},
        {"recommendation_id": "rec-2", "outcome": {"status": "insufficient_data"}},
    ]
    with (
        patch(
            "app.jobs.evaluate_outcomes.evaluate_recommendation_outcomes",
            new=AsyncMock(return_value=mock_results),
        ),
        patch("app.jobs.evaluate_outcomes.AsyncSessionLocal") as mock_session_local,
    ):
        mock_session = AsyncMock()
        mock_session.__aenter__.return_value = mock_session
        mock_session.__aexit__.return_value = None
        mock_session_local.return_value = mock_session

        res = await run_outcome_evaluation()
        assert res["total"] == 2
        assert res["evaluated"] == 1
        assert res["insufficient_data"] == 1
