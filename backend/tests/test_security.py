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
