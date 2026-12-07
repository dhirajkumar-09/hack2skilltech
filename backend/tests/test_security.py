"""Security, input validation, path traversal, CORS, and header hardening tests."""

from __future__ import annotations

from pathlib import Path
import sys

from fastapi.testclient import TestClient

BACKEND_ROOT = Path(__file__).resolve().parent.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.main import app


client = TestClient(app)


def test_security_headers_present_on_api_and_html() -> None:
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
    assert "camera=()" in res.headers.get("permissions-policy", "")
    csp = res.headers.get("content-security-policy", "")
    assert "script-src 'self'" in csp
    assert "object-src 'none'" in csp
    assert "frame-ancestors 'none'" in csp


def test_cors_rejects_untrusted_origin_and_disables_wildcard_credentials() -> None:
    untrusted = client.get("/api/health", headers={"Origin": "https://evil.example.com"})
    assert untrusted.headers.get("access-control-allow-origin") is None
    assert untrusted.headers.get("access-control-allow-credentials") is None

    trusted = client.get("/api/health", headers={"Origin": "http://localhost:5173"})
    assert trusted.headers.get("access-control-allow-origin") == "http://localhost:5173"
    assert trusted.headers.get("access-control-allow-credentials") is None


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


def test_copilot_handles_html_xss_payload_safely() -> None:
    res = client.post("/api/copilot/ask", json={"question": "<script>alert('xss')</script> Medicine X"})
    assert res.status_code == 200
    assert "Medicine X" in res.json()["answer"] or "Network Intelligence Summary" in res.json()["answer"]


def test_ai_status_masks_key_and_supports_live_gemini_and_fallback(monkeypatch, tmp_path: Path) -> None:  # type: ignore[no-untyped-def]
    from app import llm

    # Never expose full key in /api/ai/status
    res_status = client.get("/api/ai/status")
    assert res_status.status_code == 200
    body = res_status.json()
    raw_key = llm.get_gemini_config()[0]
    if raw_key:
        assert raw_key not in str(body)
        assert "..." in body["masked_key"]
    assert body["mode"] in ("gemini_live", "local_fallback", "local_engine")

    # Configure validation: reject too-short key
    assert client.post("/api/ai/configure", json={"api_key": "short"}).status_code == 422

    # Mock a 200 Gemini response to verify live path parses & returns gemini_live
    class FakeResp:
        status_code = 200

        def json(self) -> dict:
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


def test_allowed_origins_builder_ignores_wildcard_and_adds_render_url(monkeypatch) -> None:  # type: ignore[no-untyped-def]
    from app.main import _build_allowed_origins

    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://medsupply.onrender.com/")
    monkeypatch.setenv("ALLOWED_ORIGINS", "https://medsupply-ui.vercel.app, *, https://app.example.com/")
    origins = _build_allowed_origins()
    assert "https://medsupply.onrender.com" in origins
    assert "https://medsupply-ui.vercel.app" in origins
    assert "https://app.example.com" in origins
    assert "*" not in origins


