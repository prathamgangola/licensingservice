import base64
import json
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

ADMIN = {"X-Admin-Key": "test-admin"}


class Clock:
    def __init__(self):
        self.t = datetime(2026, 1, 1, tzinfo=UTC)

    def __call__(self):
        return self.t


@pytest.fixture
def clock():
    return Clock()


@pytest.fixture
def client(tmp_path, clock):
    app = create_app(tmp_path / "t.db", tmp_path / "k.pem", "test-admin", clock)
    return TestClient(app)


def issue(client, installation="inst-A", users=25, days=365):
    r = client.post("/admin/licenses", headers=ADMIN, json={
        "tenant": "Acme", "installation_id": installation, "max_users": users, "valid_days": days})
    assert r.status_code == 201
    return r.json()


def redeem(client, token, installation="inst-A", users=1):
    return client.post("/redeem", json={"token": token, "installation_id": installation, "users_in_use": users})


def test_valid_license_redeems(client):
    lic = issue(client)
    r = redeem(client, lic["token"])
    assert r.status_code == 200 and r.json()["valid"] is True


def test_license_is_bound_to_its_installation(client):
    lic = issue(client)
    r = redeem(client, lic["token"], installation="inst-B")
    assert r.status_code == 403 and r.json()["detail"]["reason"] == "wrong_installation"


def test_editing_the_payload_breaks_the_signature(client):
    lic = issue(client, users=5)
    body, sig = lic["token"].split(".")
    claims = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    claims["max_users"] = 5000  # try to grant ourselves more seats
    forged = base64.urlsafe_b64encode(json.dumps(claims, sort_keys=True, separators=(",", ":")).encode()).rstrip(b"=").decode()
    r = redeem(client, f"{forged}.{sig}")
    assert r.status_code == 403 and r.json()["detail"]["reason"] == "tampered_or_invalid"


def test_garbage_token_is_rejected_not_crashed(client):
    assert redeem(client, "not-a-token").status_code == 403


def test_expiry_uses_the_server_clock(client, clock):
    lic = issue(client, days=30)
    clock.t += timedelta(days=31)
    r = redeem(client, lic["token"])
    assert r.status_code == 403 and r.json()["detail"]["reason"] == "expired"


def test_user_limit_is_enforced(client):
    lic = issue(client, users=25)
    assert redeem(client, lic["token"], users=25).status_code == 200
    r = redeem(client, lic["token"], users=26)
    assert r.json()["detail"]["reason"] == "user_limit_exceeded"


def test_revoked_license_stops_working(client):
    lic = issue(client)
    assert client.post(f"/admin/licenses/{lic['license_id']}/revoke", headers=ADMIN).status_code == 200
    assert redeem(client, lic["token"]).json()["detail"]["reason"] == "revoked"


def test_renewal_retires_old_license_and_keeps_binding(client):
    old = issue(client, users=10)
    new = client.post("/admin/licenses/renew", headers=ADMIN, json={"installation_id": "inst-A", "valid_days": 365}).json()
    assert redeem(client, old["token"]).status_code == 403
    assert redeem(client, new["token"]).status_code == 200
    assert new["max_users"] == 10 and new["installation_id"] == "inst-A"


def test_renewing_an_unknown_installation_is_404(client):
    r = client.post("/admin/licenses/renew", headers=ADMIN, json={"installation_id": "nope", "valid_days": 1})
    assert r.status_code == 404


def test_every_redemption_attempt_is_audited(client, clock):
    lic = issue(client, users=2)
    redeem(client, lic["token"], users=1)
    clock.t += timedelta(hours=1)
    redeem(client, lic["token"], users=3)
    log = client.get(f"/admin/licenses/{lic['license_id']}/redemptions", headers=ADMIN).json()
    assert [(e["accepted"], e["reason"]) for e in log] == [(1, "valid"), (0, "user_limit_exceeded")]
    assert log[1]["redeemed_at"] > log[0]["redeemed_at"]


def test_admin_endpoints_need_the_key(client):
    r = client.post("/admin/licenses", json={"tenant": "x", "installation_id": "y", "max_users": 1, "valid_days": 1})
    assert r.status_code == 401


def test_admin_key_is_mandatory_at_startup(tmp_path, monkeypatch):
    monkeypatch.delenv("LICENSE_ADMIN_KEY", raising=False)
    with pytest.raises(RuntimeError):
        create_app(tmp_path / "t.db", tmp_path / "k.pem")


def test_public_key_is_published(client):
    assert "BEGIN PUBLIC KEY" in client.get("/public-key").json()["pem"]


def test_list_shows_status_and_latest_usage(client, clock):
    a = issue(client, installation="inst-A", users=10, days=30)
    b = issue(client, installation="inst-B", users=10, days=365)
    c = issue(client, installation="inst-C", users=10, days=365)
    redeem(client, a["token"], installation="inst-A", users=4)
    redeem(client, a["token"], installation="inst-A", users=7)
    redeem(client, a["token"], installation="inst-A", users=99)  # rejected: must not count as usage
    client.post(f"/admin/licenses/{c['license_id']}/revoke", headers=ADMIN)
    clock.t += timedelta(days=31)  # a expires
    rows = {r["id"]: r for r in client.get("/admin/licenses", headers=ADMIN).json()}
    assert rows[a["license_id"]]["status"] == "expired"
    assert rows[a["license_id"]]["users_in_use"] == 7
    assert rows[a["license_id"]]["attempts"] == 3
    assert rows[b["license_id"]]["status"] == "active" and rows[b["license_id"]]["users_in_use"] is None
    assert rows[c["license_id"]]["status"] == "revoked"
    assert [r["id"] for r in client.get("/admin/licenses", headers=ADMIN).json()] == [c["license_id"], b["license_id"], a["license_id"]]


def test_list_requires_admin(client):
    assert client.get("/admin/licenses").status_code == 401
