"""Security, input validation, path traversal, CORS, and header hardening tests."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app, rate_limiter


client = TestClient(app)


@pytest.fixture(autouse=True)
def _isolate_security_test_state(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    from app import llm

    monkeypatch.setattr(llm, "ENV_PATH", tmp_path / ".env")
    rate_limiter.reset()
    yield
    rate_limiter.reset()


def test_security_headers_present_on_api_and_html() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert res.headers.get("cross-origin-opener-policy") == "same-origin"
    assert res.headers.get("cross-origin-resource-policy") == "same-origin"
    assert res.headers.get("x-permitted-cross-domain-policies") == "none"
    assert res.headers.get("cache-control") == "no-store"
    assert "camera=()" in res.headers.get("permissions-policy", "")
    csp = res.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "style-src 'self' https://fonts.googleapis.com;" in csp
    assert "'unsafe-inline'" not in csp
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp

    res_https = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert "max-age=31536000" in res_https.headers.get("strict-transport-security", "")


def test_cors_rejects_untrusted_origin_and_disables_wildcard_credentials() -> None:
    untrusted = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert untrusted.headers.get("access-control-allow-origin") is None
    assert untrusted.headers.get("access-control-allow-credentials") is None

    trusted = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert trusted.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert trusted.headers.get("access-control-allow-credentials") is None


def test_cors_preflight_allows_x_admin_token_for_trusted_origin() -> None:
    preflight = client.options(
        "/api/ai/configure",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-Admin-Token",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5173"
    allowed_headers = preflight.headers.get("access-control-allow-headers", "").lower()
    assert "content-type" in allowed_headers
    assert "x-admin-token" in allowed_headers

    untrusted_preflight = client.options(
        "/api/ai/configure",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "Content-Type, X-Admin-Token",
        },
    )
    assert untrusted_preflight.headers.get("access-control-allow-origin") is None


def test_path_traversal_and_unknown_api_routes_blocked() -> None:
    # Unknown API route must 404 instead of falling back to SPA index.html
    res_api = client.get("/api/nonexistent-endpoint")
    assert res_api.status_code == 404

    # Attempt directory traversal into backend files
    for bad_path in ["/../../backend/app/main.py", "/../backend/data/state.json", "/..%2f..%2fbackend/app/seed.py"]:
        res = client.get(bad_path)
        assert "FastAPI" not in res.text
        assert "build_initial_state" not in res.text
        assert "BAT-" not in res.text


def test_input_validation_bounds_and_invalid_ids() -> None:
    # Invalid / extreme numeric values rejected with 422
    assert (
        client.post(
            "/api/inventory/batch",
            json={
                "facility_id": "FAC-A",
                "medicine_id": "MED-X",
                "lot_number": "LOT-1",
                "quantity": -5,
                "days_until_expiry": 30,
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/inventory/consume",
            json={"facility_id": "FAC-A", "medicine_id": "MED-X", "units_consumed": 0},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/simulation/advance",
            json={"days": 365},
        ).status_code
        == 422
    )
    assert client.post("/api/copilot/ask", json={"question": ""}).status_code == 422
    assert client.post("/api/copilot/ask", json={"question": "x" * 501}).status_code == 422

    # Non-existent entity IDs return clean 404 rather than unhandled 500
    assert (
        client.post(
            "/api/inventory/batch",
            json={
                "facility_id": "FAC-NOPE",
                "medicine_id": "MED-X",
                "lot_number": "LOT-1",
                "quantity": 10,
                "days_until_expiry": 30,
            },
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/redistribution/custom",
            json={
                "medicine_id": "MED-NOPE",
                "from_facility_id": "FAC-A",
                "to_facility_id": "FAC-B",
                "quantity": 5,
                "execute_immediately": False,
            },
        ).status_code
        == 404
    )


def test_copilot_handles_html_xss_payload_safely(monkeypatch: pytest.MonkeyPatch) -> None:
    for env_var in ("LLM_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(env_var, "")
    res = client.post("/api/copilot/ask", json={"question": "<script>alert('xss')</script> Medicine X"})
    assert res.status_code == 200
    assert "Medicine X" in res.json()["answer"] or "Network Intelligence Summary" in res.json()["answer"]


def test_ai_status_masks_key_and_supports_live_gemini_and_fallback(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from app import llm

    # Never expose full key in /api/ai/status (mock HTTP so test stays offline & deterministic)
    class StatusFakeResp:
        status_code = 200

        def json(self) -> dict[str, object]:
            return {"choices": [{"message": {"content": "OK"}}]}

    monkeypatch.setenv("LLM_API_KEY", "gsk_FakeStatusKey12345")
    monkeypatch.setattr(llm.httpx, "post", lambda *args, **kwargs: StatusFakeResp())
    res_status = client.get("/api/ai/status")
    assert res_status.status_code == 200
    body = res_status.json()
    assert "gsk_FakeStatusKey12345" not in str(body)
    assert "..." in body["masked_key"]
    assert body["mode"] in ("gemini_live", "groq_live", "openai_live", "openrouter_live", "local_fallback", "local_engine")

    # Configure validation: reject too-short key and newline/character injection
    assert client.post("/api/ai/configure", json={"api_key": "short"}).status_code == 422
    assert client.post("/api/ai/configure", json={"api_key": "gsk_validprefix1234\nBAD=1"}).status_code == 422
    assert client.post("/api/ai/configure", json={"api_key": "gsk_validprefix1234", "model": "bad model!"}).status_code == 422

    # Mock a 200 Gemini response to verify live path parses & returns gemini_live
    class FakeResp:
        status_code = 200

        def json(self) -> dict[str, object]:
            return {"candidates": [{"content": {"parts": [{"text": "Gemini grounded insight: transfer 35 units."}]}}]}

    monkeypatch.setenv("LLM_API_KEY", "AQ.FakeTestKey123456")
    monkeypatch.setenv("LLM_MODEL", "gemini-2.5-flash")
    monkeypatch.setattr(llm.httpx, "post", lambda *args, **kwargs: FakeResp())

    res_live = client.post("/api/copilot/ask", json={"question": "Why is Facility A at risk?"})
    assert res_live.status_code == 200
    assert res_live.json()["engine_source"] == "gemini_live"
    assert "Gemini grounded insight" in res_live.json()["answer"]

    # Mock save_gemini_key to isolated temp .env file and restore env cleanly
    monkeypatch.setenv("LLM_API_KEY", "AQ.AnotherTestKey7890")
    saved = llm.save_gemini_key("AQ.AnotherTestKey7890", "gemini-2.5-flash", env_path=tmp_path / ".env")
    assert saved["connected"] is True
    assert "AQ.Anot..." in saved["masked_key"]

    # Multi-provider prefix detection (including mismatched model override safety)
    assert llm._detect_provider("gsk_test123", "gpt-4o-mini") == ("groq", "qwen/qwen3.8-27b")
    assert llm._detect_provider("sk-or-test123", "gemini-2.5-flash") == ("openrouter", "google/gemini-2.0-flash-001")
    assert llm._detect_provider("sk-proj-test123", "qwen/qwen3.8-27b") == ("openai", "gpt-4o-mini")
    assert llm._detect_provider("AIzaSyTest123", "gpt-4o-mini") == ("gemini", "gemini-2.5-flash")


def test_allowed_origins_builder_ignores_wildcard_and_adds_render_url(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.main import _build_allowed_origins

    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://medsupply.onrender.com/")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://medsupply-ui.vercel.app, *, https://app.example.com/")
    origins = _build_allowed_origins()
    assert "https://medsupply.onrender.com" in origins
    assert "https://medsupply-ui.vercel.app" in origins
    assert "https://app.example.com" in origins
    assert "*" not in origins


def test_ai_configure_admin_token_and_readonly_guard(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("READONLY_AI_CONFIG", "true")
    monkeypatch.delenv("MEDSUPPLY_ADMIN_TOKEN", raising=False)
    blocked_ro = client.post("/api/ai/configure", json={"api_key": "gsk_fake_test_key_12345"})
    assert blocked_ro.status_code == 403

    monkeypatch.setenv("READONLY_AI_CONFIG", "false")
    monkeypatch.setenv("MEDSUPPLY_ADMIN_TOKEN", "ops-secret-token")
    missing_tok = client.post("/api/ai/configure", json={"api_key": "gsk_fake_test_key_12345"})
    assert missing_tok.status_code == 403
    wrong_tok = client.post(
        "/api/ai/configure",
        json={"api_key": "gsk_fake_test_key_12345"},
        headers={"X-Admin-Token": "wrong-token"},
    )
    assert wrong_tok.status_code == 403

    monkeypatch.setattr(
        "app.main.save_gemini_key",
        lambda api_key, model=None: {
            "provider": "groq",
            "model": model or "qwen/qwen3.8-27b",
            "masked_key": "gsk_fak...2345",
            "connected": True,
            "mode": "groq_live",
        },
    )
    allowed = client.post(
        "/api/ai/configure",
        json={"api_key": "gsk_fake_test_key_12345"},
        headers={"X-Admin-Token": "ops-secret-token"},
    )
    assert allowed.status_code == 200
    assert allowed.json()["connected"] is True


def test_rate_limiter_enforces_429_on_burst(monkeypatch: pytest.MonkeyPatch) -> None:
    for env_var in ("LLM_API_KEY", "GROQ_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY"):
        monkeypatch.setenv(env_var, "")

    statuses = [client.post("/api/copilot/ask", json={"question": "Medicine X"}).status_code for _ in range(41)]
    assert all(code == 200 for code in statuses[:40])
    assert statuses[-1] == 429

    # Subsequent throttled call must include Retry-After header
    limited = client.post("/api/copilot/ask", json={"question": "Medicine X"})
    assert limited.status_code == 429
    assert int(limited.headers.get("retry-after", "0")) >= 1


def test_safe_id_path_validation_rejects_malformed_ids() -> None:
    assert client.post("/api/transfers/TRF;DROP/approve", json={"authorized_by": "QA"}).status_code == 422
    assert client.get("/api/predictions/FAC;DROP/MED-X").status_code == 422
    assert client.post("/api/procurement/PO$BAD/receive").status_code == 422


def test_store_recovers_gracefully_from_corrupt_state_file(tmp_path: Path) -> None:
    from app.store import SupplyStore

    corrupt_path = tmp_path / "state.json"
    corrupt_path.write_text("{not valid json!!", encoding="utf-8")

    recovered = SupplyStore(data_path=corrupt_path)
    payload = recovered.get_dashboard_payload()
    assert payload["kpis"]["total_medicines_tracked"] == 24
    assert not (tmp_path / "state.json.tmp").exists()


