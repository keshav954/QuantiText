"""
Tests for copilot service — SQL validation and injection prevention.
"""

from __future__ import annotations

import pytest

from app.services.copilot_service import (
    _infer_chart_type,
    _inject_org_id,
    _validate_sql,
    validate_and_secure_sql,
)

# ── SQL validation ──────────────────────────────────────────────────────────────


def test_validate_and_secure_sql_valid():
    sql = "SELECT sku, total_revenue FROM v_sales_by_product WHERE org_id = '<org_id>'"
    secured = validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")
    assert "11111111-1111-1111-1111-111111111111" in secured
    assert "v_sales_by_product" in secured


def test_validate_and_secure_sql_injects_missing_org():
    sql = "SELECT * FROM v_kpi_daily WHERE sale_date >= CURRENT_DATE"
    secured = validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")
    assert "org_id = '11111111-1111-1111-1111-111111111111'" in secured


def test_validate_and_secure_sql_blocks_unauthorized_table():
    sql = "SELECT * FROM users WHERE org_id = '<org_id>'"
    with pytest.raises(ValueError, match="not permitted"):
        validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")


def test_validate_and_secure_sql_blocks_functions():
    sql = "SELECT pg_sleep(5) FROM v_kpi_daily WHERE org_id = '<org_id>'"
    with pytest.raises(ValueError, match="not permitted"):
        validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")


def test_tenant_isolation_cannot_read_another_org():
    """WHERE org_id = '<another>' must still be bounded to the requester's org."""
    my_org = "11111111-1111-1111-1111-111111111111"
    other_org = "22222222-2222-2222-2222-222222222222"
    sql = f"SELECT * FROM daily_sales WHERE org_id = '{other_org}'"
    secured = validate_and_secure_sql(sql, my_org)
    assert f"SELECT * FROM daily_sales WHERE org_id = '{my_org}'" in secured


def test_tenant_isolation_org_id_tautology():
    """WHERE org_id = org_id must still be bounded to the requester's org."""
    my_org = "11111111-1111-1111-1111-111111111111"
    sql = "SELECT * FROM daily_sales WHERE org_id = org_id"
    secured = validate_and_secure_sql(sql, my_org)
    assert f"SELECT * FROM daily_sales WHERE org_id = '{my_org}'" in secured


def test_tenant_isolation_or_1_equals_1():
    """WHERE org_id = '<mine>' OR 1=1 must not widen access beyond requester's org."""
    my_org = "11111111-1111-1111-1111-111111111111"
    sql = f"SELECT * FROM daily_sales WHERE org_id = '{my_org}' OR 1=1"
    secured = validate_and_secure_sql(sql, my_org)
    assert f"SELECT * FROM daily_sales WHERE org_id = '{my_org}'" in secured


def test_tenant_isolation_subquery_without_filter():
    """Subquery SELECT (SELECT SUM(revenue) FROM daily_sales) must have daily_sales scoped."""
    my_org = "11111111-1111-1111-1111-111111111111"
    sql = "SELECT (SELECT SUM(revenue) FROM daily_sales) AS total FROM products"
    secured = validate_and_secure_sql(sql, my_org)
    assert f"SELECT * FROM daily_sales WHERE org_id = '{my_org}'" in secured
    assert f"SELECT * FROM products WHERE org_id = '{my_org}'" in secured


def test_validate_and_secure_sql_blocks_pg_ls_dir():
    """SELECT pg_ls_dir('/') must be blocked by the function allowlist."""
    sql = "SELECT pg_ls_dir('/')"
    with pytest.raises(ValueError, match="not permitted"):
        validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")


def test_validate_and_secure_sql_with_cte():
    sql = "WITH monthly AS (SELECT * FROM v_kpi_daily) SELECT * FROM monthly"
    secured = validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")
    assert "WITH monthly AS" in secured
    assert "11111111-1111-1111-1111-111111111111" in secured


def test_validate_and_secure_sql_with_conversational_wrapping():
    sql = "Here is the SQL query you requested:\n```sql\nSELECT * FROM v_kpi_daily\n```\nHope this helps!"
    secured = validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")
    assert "SELECT" in secured
    assert "v_kpi_daily" in secured


def test_validate_and_secure_sql_supporting_tables():
    sql = "SELECT p.name, c.name FROM products p JOIN categories c ON p.category_id = c.id"
    secured = validate_and_secure_sql(sql, "11111111-1111-1111-1111-111111111111")
    assert "products" in secured
    assert "categories" in secured


def test_valid_select_passes():
    sql = "SELECT * FROM v_kpi_daily WHERE org_id = 'xxx' LIMIT 10"
    result = _validate_sql(sql)
    assert result.upper().startswith("SELECT")


def test_strips_markdown_fences():
    sql = "```sql\nSELECT 1\n```"
    result = _validate_sql(sql)
    assert result == "SELECT 1"


def test_strips_markdown_fences_no_lang():
    sql = "```\nSELECT 1\n```"
    result = _validate_sql(sql)
    assert result == "SELECT 1"


def test_rejects_insert():
    with pytest.raises(ValueError, match="not a SELECT"):
        _validate_sql("INSERT INTO users VALUES (1, 2)")


def test_rejects_delete():
    with pytest.raises(ValueError, match="not a SELECT"):
        _validate_sql("DELETE FROM users")


def test_rejects_drop():
    with pytest.raises(ValueError, match="Dangerous"):
        _validate_sql("SELECT 1; DROP TABLE users")


def test_rejects_update_in_cte():
    """UPDATE inside a seemingly valid query must be caught."""
    with pytest.raises(ValueError):
        _validate_sql("SELECT id FROM (UPDATE users SET role='admin' RETURNING id) t")


def test_rejects_exec():
    with pytest.raises(ValueError, match="Dangerous"):
        _validate_sql("SELECT 1; EXEC sp_executesql('DROP TABLE x')")


def test_org_id_injection():
    sql = "SELECT * FROM v_kpi_daily WHERE org_id = '<org_id>'"
    result = _inject_org_id(sql, "my-org-uuid")
    assert "'my-org-uuid'" in result
    assert "<org_id>" not in result


def test_org_id_injection_quoted():
    sql = "SELECT * FROM v_kpi_daily WHERE org_id = '<org_id>'"
    result = _inject_org_id(sql, "abc-123")
    assert result == "SELECT * FROM v_kpi_daily WHERE org_id = 'abc-123'"


# ── Chart type inference ────────────────────────────────────────────────────────


def test_infer_line_chart_from_question():
    assert _infer_chart_type("show daily revenue trend", ["sale_date", "revenue"]) == "line"


def test_infer_bar_chart_top():
    assert _infer_chart_type("top 10 products by revenue", ["product", "revenue"]) == "bar"


def test_infer_pie_breakdown():
    assert _infer_chart_type("breakdown by category", ["category", "revenue"]) == "pie"


def test_infer_line_from_date_column():
    assert _infer_chart_type("give me the numbers", ["date", "value"]) == "line"


def test_infer_table_fallback():
    assert _infer_chart_type("how many users", ["user_count"]) == "table"


@pytest.mark.asyncio
async def test_record_message_feedback_saves_metadata():
    """Verify copilot_service.record_message_feedback properly updates message metadata."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock

    from app.services.copilot_service import record_message_feedback

    db = AsyncMock()
    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    message_id = uuid.uuid4()

    mock_row = {"id": message_id, "metadata": {"sql": "SELECT 1"}}
    res = MagicMock()
    res.mappings = MagicMock(return_value=MagicMock(first=MagicMock(return_value=mock_row)))
    db.execute.return_value = res

    saved = await record_message_feedback(
        db,
        org_id=org_id,
        user_id=user_id,
        message_id=message_id,
        rating="up",
        comment="Accurate query",
    )
    assert saved is True
    assert db.execute.call_count == 2
    update_call = db.execute.call_args_list[1]
    params = update_call[0][1]
    import json

    meta = json.loads(params["meta"])
    assert meta["feedback"]["rating"] == "up"
    assert meta["feedback"]["comment"] == "Accurate query"
    assert meta["feedback"]["user_id"] == str(user_id)
    assert db.commit.called


def test_validate_and_secure_sql_allows_recommendations():
    """recommendations table is allowed and scoped to org_id."""
    my_org = "11111111-1111-1111-1111-111111111111"
    sql = "SELECT action_type, status FROM recommendations WHERE org_id = '<org_id>' LIMIT 5"
    secured = validate_and_secure_sql(sql, my_org)
    assert f"SELECT * FROM recommendations WHERE org_id = '{my_org}'" in secured


@pytest.mark.asyncio
async def test_offline_fallback_parses_formatted_result():
    """OfflineFallbackProvider.generate should parse _format_result_for_llm output accurately."""
    from app.services.copilot_service import _format_result_for_llm
    from app.services.llm.fallback_provider import OfflineFallbackProvider

    provider = OfflineFallbackProvider()
    preview = _format_result_for_llm(
        ["total_revenue", "estimated_profit", "total_orders", "avg_order_value"],
        [[12500.50, 4375.18, 250, 50.0]],
        1,
    )
    resp = await provider.generate(
        f"Question: What is the total revenue for the last 30 days?\n\nQuery Result:\n{preview}\n\nProvide a concise answer."
    )
    assert "12,500.50" in resp.text
    assert "250" in resp.text

    empty_resp = await provider.generate(
        "Question: What is the revenue?\n\nQuery Result:\nNo rows returned.\n\nProvide a concise answer."
    )
    assert "no matching records" in empty_resp.text.lower()


def test_validate_and_secure_sql_replaces_current_org_id_placeholder():
    """<current_org_id> placeholders from prompts must be replaced cleanly."""
    my_org = "11111111-1111-1111-1111-111111111111"
    sql = "SELECT SUM(total_revenue) FROM v_kpi_daily WHERE org_id = '<current_org_id>' LIMIT 1"
    secured = validate_and_secure_sql(sql, my_org)
    assert "<current_org_id>" not in secured
    assert f"org_id = '{my_org}'" in secured


@pytest.mark.asyncio
async def test_copilot_sql_fallback_on_provider_error():
    """_call_generate_sql_with_timeout falls back cleanly when primary LLM fails."""
    from unittest.mock import AsyncMock, MagicMock

    from app.services.copilot_service import _call_generate_sql_with_timeout

    failing_provider = MagicMock()
    failing_provider.generate_sql = AsyncMock(side_effect=RuntimeError("API timeout"))

    resp = await _call_generate_sql_with_timeout(
        failing_provider,
        "What is the total revenue for the last 30 days?",
        schema_context="",
        examples=[],
    )
    assert resp.provider == "offline_fallback"
    assert "SELECT" in resp.text.upper()


@pytest.mark.asyncio
async def test_copilot_cache_hit_skips_llm_and_sets_from_cache():
    """Cached chat query in Redis returns instantly with from_cache=True without calling LLM."""
    import json
    import uuid
    from unittest.mock import AsyncMock, patch

    from app.services import copilot_service

    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()

    cached_payload = json.dumps(
        {
            "answer": "Total revenue was $5,000.00.",
            "sql": f"SELECT SUM(total_revenue) FROM v_kpi_daily WHERE org_id = '{org_id}'",
            "result": {"columns": ["total_revenue"], "rows": [[5000]], "row_count": 1},
            "follow_up_suggestions": [],
        }
    )

    fake_redis = AsyncMock()
    fake_redis.get = AsyncMock(return_value=cached_payload)
    fake_db = AsyncMock()
    fake_readonly_db = AsyncMock()

    with (
        patch.object(
            copilot_service,
            "_get_or_create_session",
            new=AsyncMock(return_value=(session_id, [])),
        ),
        patch.object(
            copilot_service,
            "_save_messages",
            new=AsyncMock(return_value=uuid.uuid4()),
        ),
        patch.object(
            copilot_service, "get_provider", side_effect=AssertionError("LLM must not run")
        ),
    ):
        resp = await copilot_service.chat(
            fake_db,
            fake_readonly_db,
            org_id=org_id,
            user_id=user_id,
            question="What is total revenue?",
            redis=fake_redis,
        )

    assert resp["from_cache"] is True
    assert resp["answer"] == "Total revenue was $5,000.00."
    fake_readonly_db.execute.assert_not_called()


@pytest.mark.asyncio
async def test_copilot_fast_summarize_and_empty_rows_skip_second_llm_call():
    """Standard BI columns and empty rowsets skip the redundant 2nd LLM round-trip."""
    import uuid
    from unittest.mock import AsyncMock, MagicMock, patch

    from app.services import copilot_service
    from app.services.llm.base import LLMResponse

    org_id = uuid.uuid4()
    user_id = uuid.uuid4()
    session_id = uuid.uuid4()

    fake_provider = MagicMock()
    fake_provider.provider_name = "gemini"
    fake_provider.generate_sql = AsyncMock(
        return_value=LLMResponse(
            text=f"SELECT SUM(total_revenue) AS total_revenue FROM v_kpi_daily WHERE org_id = '{org_id}'",
            provider="gemini",
            model="gemini-flash",
        )
    )
    fake_provider.generate = AsyncMock(side_effect=AssertionError("2nd LLM call should be skipped"))

    mock_result = MagicMock()
    mock_result.keys.return_value = ["total_revenue"]
    mock_result.fetchmany.return_value = [(4200.0,)]

    fake_readonly_db = AsyncMock()
    fake_readonly_db.execute = AsyncMock(return_value=mock_result)

    with (
        patch.object(
            copilot_service,
            "_get_or_create_session",
            new=AsyncMock(return_value=(session_id, [])),
        ),
        patch.object(
            copilot_service,
            "_save_messages",
            new=AsyncMock(return_value=uuid.uuid4()),
        ),
        patch.object(copilot_service, "get_provider", return_value=fake_provider),
    ):
        resp = await copilot_service.chat(
            AsyncMock(),
            fake_readonly_db,
            org_id=org_id,
            user_id=user_id,
            question="Total revenue?",
        )

    assert "4,200.00" in resp["answer"]
    fake_provider.generate.assert_not_called()


def test_ollama_provider_skips_local_probe_on_render(monkeypatch):
    """On Render, default localhost/ollama URLs return unavailable immediately without blocking."""
    from app.services.llm.ollama_provider import OllamaProvider

    monkeypatch.setenv("RENDER", "true")
    p = OllamaProvider()
    p._base_url = "http://ollama:11434"
    assert p.is_available is False
