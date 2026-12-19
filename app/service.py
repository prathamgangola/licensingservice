"""License rules. Pure of HTTP: easy to test, easy to reuse."""
from dataclasses import dataclass
from datetime import datetime, timedelta

from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from . import crypto
from .db import Database


@dataclass
class Verdict:
    accepted: bool
    reason: str
    license_id: int | None = None
    expires_at: str | None = None
    max_users: int | None = None


class LicenseService:
    def __init__(self, db: Database, private_key: Ed25519PrivateKey, now):
        self.db = db
        self.key = private_key
        self.public_key = private_key.public_key()
        self.now = now  # injectable clock: () -> datetime (UTC)

    # --- issuing -----------------------------------------------------------
    def issue(self, tenant: str, installation_id: str, max_users: int, valid_days: int) -> dict:
        issued = self.now()
        expires = issued + timedelta(days=valid_days)
        with self.db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO licenses (tenant, installation_id, max_users, issued_at, expires_at) VALUES (?,?,?,?,?)",
                (tenant, installation_id, max_users, issued.isoformat(), expires.isoformat()),
            )
            license_id = cur.lastrowid
        payload = {
            "license_id": license_id,
            "tenant": tenant,
            "installation_id": installation_id,
            "max_users": max_users,
            "issued_at": issued.isoformat(),
            "expires_at": expires.isoformat(),
        }
        return {"license_id": license_id, "token": crypto.sign(self.key, payload), **payload}

    def renew(self, installation_id: str, valid_days: int, max_users: int | None = None) -> dict:
        """Issue a fresh license for the same installation and retire the old ones."""
        with self.db.connect() as conn:
            prev = conn.execute(
                "SELECT tenant, max_users FROM licenses WHERE installation_id=? ORDER BY id DESC LIMIT 1",
                (installation_id,),
            ).fetchone()
            if prev is None:
                raise KeyError(installation_id)
            conn.execute("UPDATE licenses SET revoked=1 WHERE installation_id=?", (installation_id,))
        return self.issue(prev["tenant"], installation_id, max_users or prev["max_users"], valid_days)

    def revoke(self, license_id: int) -> bool:
        with self.db.connect() as conn:
            return conn.execute("UPDATE licenses SET revoked=1 WHERE id=?", (license_id,)).rowcount > 0

    # --- redeeming ---------------------------------------------------------
    def redeem(self, token: str, installation_id: str, users_in_use: int) -> Verdict:
        verdict = self._check(token, installation_id, users_in_use)
        with self.db.connect() as conn:
            conn.execute(
                "INSERT INTO redemptions (license_id, redeemed_at, users_in_use, accepted, reason) VALUES (?,?,?,?,?)",
                (verdict.license_id, self.now().isoformat(), users_in_use, int(verdict.accepted), verdict.reason),
            )
        return verdict

    def _check(self, token: str, installation_id: str, users_in_use: int) -> Verdict:
        # 1. Signature: any edit to the payload fails here.
        try:
            claims = crypto.verify(self.public_key, token)
        except crypto.InvalidLicense:
            return Verdict(False, "tampered_or_invalid")
        lid = claims["license_id"]
        # 2. Binding: the license works only on the installation it was issued for.
        if claims["installation_id"] != installation_id:
            return Verdict(False, "wrong_installation", lid)
        # 3. State: server-side, so a copied file can't un-revoke itself.
        with self.db.connect() as conn:
            row = conn.execute("SELECT revoked FROM licenses WHERE id=?", (lid,)).fetchone()
        if row is None or row["revoked"]:
            return Verdict(False, "revoked", lid)
        # 4. Expiry against the SERVER clock, never the client's.
        expires = datetime.fromisoformat(claims["expires_at"])
        if self.now() >= expires:
            return Verdict(False, "expired", lid, claims["expires_at"], claims["max_users"])
        # 5. Entitlement: users in use against the contracted maximum.
        if users_in_use > claims["max_users"]:
            return Verdict(False, "user_limit_exceeded", lid, claims["expires_at"], claims["max_users"])
        return Verdict(True, "valid", lid, claims["expires_at"], claims["max_users"])

    def list_licenses(self) -> list[dict]:
        """All licenses, newest first, with status and latest accepted usage."""
        with self.db.connect() as conn:
            rows = conn.execute(
                """
                SELECT l.*,
                  (SELECT COUNT(*) FROM redemptions r WHERE r.license_id = l.id) AS attempts,
                  (SELECT users_in_use FROM redemptions r
                     WHERE r.license_id = l.id AND r.accepted = 1 ORDER BY r.id DESC LIMIT 1) AS users_in_use,
                  (SELECT redeemed_at FROM redemptions r
                     WHERE r.license_id = l.id AND r.accepted = 1 ORDER BY r.id DESC LIMIT 1) AS last_redeemed_at
                FROM licenses l ORDER BY l.id DESC
                """
            ).fetchall()
        now = self.now()
        out = []
        for r in rows:
            d = dict(r)
            if d["revoked"]:
                d["status"] = "revoked"
            elif now >= datetime.fromisoformat(d["expires_at"]):
                d["status"] = "expired"
            else:
                d["status"] = "active"
            out.append(d)
        return out

    def redemptions(self, license_id: int) -> list[dict]:
        with self.db.connect() as conn:
            rows = conn.execute(
                "SELECT redeemed_at, users_in_use, accepted, reason FROM redemptions WHERE license_id=? ORDER BY id",
                (license_id,),
            ).fetchall()
        return [dict(r) for r in rows]
